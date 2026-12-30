-- The Ticino in a BeamMP session (GE extension 'ticino_mp'); does nothing outside one, or in another level.
-- BeamMP itself brings the other players' cars. This adds what a map larger than the game holds at once needs, as
-- BeamNG.Earth does for the whole world (its mpsession.lua, MIT, THIRD_PARTY.md):
--   * with the server plugin beamng/ticino/beammp/Server/TicinoNG: every player's place each POSE_S, so the others are
--     on the map (M) by name and one can go to them; a player who joins far from the others is taken to them; the
--     server's time of day and one clock for the traffic lights;
--   * the other cars: far ones not spawned, those over ground this game does not hold float (mpcars.lua);
--   * their dents (mpdamage.lua), the time trials (mpraces.lua).
-- Without the plugin all works but the places on the map, the go-to and the clock.
--
-- Console:  dump(ticino_mp.status())   ticino_mp.goTo('<player id>')

local simhold = require('ticino/simhold')
local mpcars = require('ticino/mpcars')
local mpdamage = require('ticino/mpdamage')
local mpraces = require('ticino/mpraces')
local landings = require('ticino/landings')

local M = {}

M.PROTO = 1                 -- as the plugin's G.PROTO
M.POSE_S = 2
M.CHECK_S = 0.5
M.CLEAR_M = 9               -- no player this near the place where a car is put
M.BESIDE_M = { 0, 25, 50, 80, 120 }     -- looked for a free place this far behind and before the other player
M.LIFT = 0.8
M.TIME_OFF = 0.004          -- the time of day is corrected when it is farther off than this (of a day: 6 minutes)
M.LIGHTS_OFF_S = 1          -- and the traffic lights' clock

local on = false
local handlers = false
local players = {}          -- server player id -> { x, y, z, h, name }
local poseIn, checkIn = 0, 0
local joined = false        -- the next pose is the first one: the plugin may answer with a place to go to
local went = false
local stats = { poses = 0, lists = 0, went = 0 }

local function stream() return rawget(_G, 'ticino_stream') end

local function active()
  local s = stream()
  return s ~= nil and s.running ~= nil and s.running() and simhold.inSession()
end

local function player()
  local veh = rawget(_G, 'getPlayerVehicle') and getPlayerVehicle(0)
  return veh and simhold.own(veh) and veh or nil
end

local function decode(s)
  local ok, d = pcall(jsonDecode, s)
  return ok and type(d) == 'table' and d or nil
end

local function num(v)
  v = tonumber(v)
  return v and v == v and math.abs(v) < 1e7 and v or nil
end

-- ---------------------------------------------------------------- going to another player
-- The free lane near (x, y) with nobody on it, or nil
function M.landing(x, y, h, list)
  if not landings.ready() then return nil end
  local a = math.rad(h or 0)
  local first
  for _, d in ipairs(M.BESIDE_M) do
    for side = -1, d > 0 and 1 or -1, 2 do
      local p = landings.nearest(x + math.sin(a) * d * side, y + math.cos(a) * d * side)
      if not p then return first end
      first = first or p
      local free = true
      for _, q in pairs(list) do
        if (q.x - p.x) ^ 2 + (q.y - p.y) ^ 2 < M.CLEAR_M ^ 2 then free = false end
      end
      if free then return p end
    end
  end
  return first
end

local function goNear(x, y, h, what)
  local others, me = {}, mpcars.myPid()
  for pid, q in pairs(players) do if pid ~= me then others[pid] = q end end
  local p = M.landing(x, y, h, others)
  if not p then return { ok = false, error = 'no road there' } end
  local rot = quatFromDir(vec3(-math.cos(p.h), -math.sin(p.h), 0), vec3(0, 0, 1))       -- (a car looks along its -y)
  local veh = player()
  local wm = rawget(_G, 'ticino_worldmap')
  if wm and wm.close then wm.close() end
  if veh then
    spawn.safeTeleport(veh, vec3(p.x, p.y, p.z + M.LIFT), rot)
    if core_camera and core_camera.resetCamera then core_camera.resetCamera(0) end
  elseif core_camera and core_camera.setPosRot then       -- (BeamMP joins without a car: it is spawned at the camera)
    local q = quatFromDir(vec3(math.cos(p.h), math.sin(p.h), -0.15), vec3(0, 0, 1))
    core_camera.setPosRot(0, p.x, p.y, p.z + 3, q.x, q.y, q.z, q.w)
  end
  stats.went = stats.went + 1
  log('I', 'ticino', string.format('BeamMP: to %s, (%.0f, %.0f)', what, p.x, p.y))
  return { ok = true }
end

function M.goTo(pid)
  local p = players[tostring(pid)]
  if not on or not p then return { ok = false, error = 'this player is not on the map' } end
  return goNear(p.x, p.y, p.h, tostring(p.name))
end

-- the others, for the map: { { pid, name, x, y, h } } by name
function M.others()
  local out, me = {}, mpcars.myPid()
  if not on then return out end
  for pid, p in pairs(players) do
    if pid ~= me then out[#out + 1] = { pid = pid, name = p.name, x = p.x, y = p.y, h = p.h } end
  end
  table.sort(out, function(a, b) if a.name ~= b.name then return a.name < b.name end return a.pid < b.pid end)
  return out
end

function M.online() return on end

-- ---------------------------------------------------------------- the plugin's messages
local function onPlayers(data)
  local d = on and decode(data)
  if not d or type(d.p) ~= 'table' then return end
  stats.lists = stats.lists + 1
  players = {}
  for pid, p in pairs(d.p) do
    local x, y = num(p.x), num(p.y)
    if x and y then
      players[tostring(pid)] = { x = x, y = y, z = num(p.z) or 0, h = num(p.h), name = tostring(p.name or ('player ' .. pid)) }
    end
  end
  mpcars.setOwners(players)
  local L, t = rawget(_G, 'ticino_lights'), num(d.t)
  if t and L and L.setClock then L.setClock(t, M.LIGHTS_OFF_S) end
end

local function onGoTo(data)
  local d = on and not went and decode(data)
  local x, y = d and num(d.x), d and num(d.y)
  if not (x and y) then return end
  went = true
  goNear(x, y, num(d.h), 'the other players')
end

-- { hours = 0..24, speed = times real time (0: it stands) }
local function onTime(data)
  local d = on and decode(data)
  local hours, ce = d and num(d.hours), rawget(_G, 'core_environment')
  if not hours or not (ce and ce.getTimeOfDay and ce.setTimeOfDay) then return end
  local tod = ce.getTimeOfDay()
  if type(tod) ~= 'table' then return end
  local want, speed = (hours / 24 + 0.5) % 1, num(d.speed) or 0        -- (the game's 0 is noon)
  local diff = math.abs(((tod.time or 0) - want + 0.5) % 1 - 0.5)
  local play = speed > 0
  if diff <= M.TIME_OFF and (tod.play or false) == play then return end
  tod.time, tod.play = want, play
  if play then tod.dayScale, tod.nightScale, tod.dayLength = 1, 1, 86400 / speed end
  ce.setTimeOfDay(tod)
end

local function events()
  if handlers or not rawget(_G, 'AddEventHandler') then return end
  AddEventHandler('ticinoPlayers', onPlayers, 'ticino_mp')
  AddEventHandler('ticinoGoTo', onGoTo, 'ticino_mp')
  AddEventHandler('ticinoTime', onTime, 'ticino_mp')
  handlers = true
end

local function pose()
  local s = stream()
  local x, y = s.place()
  if not x or not rawget(_G, 'TriggerServerEvent') then return end
  local veh, h, z = player(), nil, 0
  if veh then
    local p, d = veh:getPosition(), veh:getDirectionVector()
    x, y, z, h = p.x, p.y, p.z, math.deg(math.atan2(d.x, d.y)) % 360
  end
  local r = function(v) return math.floor(v * 10 + 0.5) / 10 end
  TriggerServerEvent('ticinoPose', jsonEncode({ v = M.PROTO, x = r(x), y = r(y), z = r(z), h = h and r(h) or nil,
    joined = joined }))
  joined = false
  stats.poses = stats.poses + 1
end

-- ---------------------------------------------------------------- the session
local function begin()
  on, joined, went, players = true, true, false, {}
  poseIn, checkIn = 0, 0
  mpcars.start()
  mpdamage.start()
  mpraces.on()
  log('I', 'ticino', 'BeamMP session on the Ticino')
  local s = stream()
  if s.noZones and s.noZones() then
    log('E', 'ticino', 'BeamMP: no zone files. BeamMP switches off the mods the server does not send: start the game with start_ticino.ps1 -Online')
    local gh = rawget(_G, 'guihooks')
    if gh then
      pcall(gh.trigger, 'toastrMsg', { type = 'error', title = 'Ticino: no towns and no roads',
        msg = 'Online, the zones come from the Ticino server on this PC, and it is not running. Close the game and start it with "Start Ticino Online".',
        config = { timeOut = 60000 } })
    end
  end
end

local function finish()
  if not on then return end
  on, players = false, {}
  mpcars.stop()
  mpdamage.stop()
  mpraces.off()
  simhold.stop()
  log('I', 'ticino', 'BeamMP session over')
end

function M.onUpdate(dt)
  if not active() then
    if on then finish() end
    return
  end
  events()
  mpcars.install()             -- (BeamMP's extensions load after ours, and again on a Lua reload)
  mpdamage.install()
  if not on then begin() end
  local s = stream()
  mpcars.setPlace(s.place())
  mpcars.tick(dt)
  mpdamage.frame()
  mpraces.frame()
  poseIn = poseIn - (dt or 0)
  if poseIn <= 0 then
    poseIn = M.POSE_S
    pose()
  end
  checkIn = checkIn - (dt or 0)
  if checkIn > 0 then return end
  checkIn = M.CHECK_S
  mpraces.on()
  local others, own = mpcars.check(s.ready() and { solid = s.solid, inWindow = s.inWindow } or nil)
  local x, y = s.place()
  if x then mpdamage.check(others, own, players, { pid = mpcars.myPid(), x = x, y = y }, M.CHECK_S) end
end

function M.onVehicleSpawned() checkIn = 0 end        -- (a car over no ground must not fall first)
function M.onGameStateUpdate(state) if on then mpraces.onState(state) end end
function M.onBeamMPServerLeave() finish() end
function M.onClientEndMission() finish() end
function M.onExtensionUnloaded() finish() end

function M.status()
  local n = 0
  for _ in pairs(players) do n = n + 1 end
  return { on = on, players = n, stats = stats, cars = mpcars.status(), damage = mpdamage.stats, carHeld = simhold.held() }
end

mpdamage.init(mpcars)

return M
