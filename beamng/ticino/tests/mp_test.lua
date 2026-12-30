-- The BeamMP side of the mod (mp.lua, mpcars.lua, mpdamage.lua, simhold.lua, mpraces.lua) under LuaJIT, with stubs of the
-- game and of BeamMP's client: tests/test_beammp.py. PLUGIN: the server plugin's table is a test of its own.
package.path = 'mod/lua/ge/extensions/?.lua;' .. package.path
local function check(ok, what) if not ok then error('FAILED: ' .. what, 2) end end

-- ---- the game
local logs = {}
function log(l, _, m) logs[#logs + 1] = l .. ' ' .. m end
function vec3(x, y, z) return { x = x, y = y, z = z } end
function quatFromDir() return { x = 0, y = 0, z = 0, w = 1 } end
local cars, player = {}, nil
local function car(id, x, y, v)
  local o = { id = id, p = vec3(x, y, 300), v = v or vec3(0, 0, 0), active = 1, cmds = {} }
  function o:getID() return self.id end
  function o:getPosition() return self.p end
  function o:getVelocity() return self.v end
  function o:getDirectionVector() return vec3(0, 1, 0) end
  function o:setActive(a) self.active = a end
  function o:getActive() return self.active == 1 end
  function o:queueLuaCommand(c)
    self.cmds[#self.cmds + 1] = c
    local g = c:match('^obj:setGravity%((.-)%)$')
    if g then self.g = tonumber(g) end
  end
  function o:getRefNodeId() return 0 end
  function o:applyClusterVelocityScaleAdd() self.v = vec3(0, 0, 0); self.stopped = (self.stopped or 0) + 1 end
  cars[id] = o
  return o
end
function getObjectByID(id) return cars[id] end
function getPlayerVehicle() return player and cars[player] end
local paused = false
simTimeAuthority = { pause = function(v) paused = v end, getPause = function() return paused end,
  pushPauseRequest = function() paused = true end, popPauseRequest = function() paused = false end }
core_environment = { getGravity = function() return -9.81 end }
map = { objects = {} }
local camera = vec3(0, 0, 300)
core_camera = { getPosition = function() return camera end, setPosRot = function(_, x, y, z) camera = vec3(x, y, z) end }
local teleported
spawn = { safeTeleport = function(veh, p) teleported = p; veh.p = p end }
gameplay_playmodeMarkers = { validPlaymodeMarkersStates = { freeroam = true, career = true } }

-- ---- the streamer: a window of 1536 m round the car, a bridge's collision cell at x 500..564 that is not there yet
local running, bridge = true, false
ticino_stream = {
  running = function() return running end, ready = function() return true end, noZones = function() return false end,
  place = function() local v = getPlayerVehicle(); if v then return v.p.x, v.p.y end return camera.x, camera.y end,
}
function ticino_stream.inWindow(x, y, m)
  local a, b = ticino_stream.place()
  return math.abs(x - a) <= 768 - (m or 0) and math.abs(y - b) <= 768 - (m or 0)
end
function ticino_stream.solid(x, y) return ticino_stream.inWindow(x, y, 0) and (bridge or x < 500 or x > 564) end

-- ---- BeamMP's client, as far as we touch it
local session = true
MPCoreNetwork = { isMPSession = function() return session end }
MPConfig = { getPlayerServerID = function() return 1 end }
local handlers, sent = {}, {}
function AddEventHandler(n, f) handlers[n] = f end
function TriggerServerEvent(n, d) sent[#sent + 1] = { n, d } end
local queueSetting = false
settings = { getValue = function(k) if k == 'enableSpawnQueue' then return queueSetting end end }
UI = { showNotification = function() error('notice') end, updateQueue = function() end }
local recs, moved, spawned, edits, nextGid = {}, {}, {}, {}, 100
local function pid(sid) return tonumber(sid:match('^%d+')) end
MPVehicleGE = {
  getVehicles = function() return recs end,
  isOwn = function(g) for _, r in pairs(recs) do if r.gameVehicleID == g then return r.isLocal end end return cars[g] ~= nil end,
  getVehicleByGameID = function(g) for _, r in pairs(recs) do if r.gameVehicleID == g then return r end end end,
  getGameVehicleID = function(sid) return recs[sid] and recs[sid].gameVehicleID or -1 end,
  handle = function(raw)
    local code = raw:sub(1, 1)
    if code == 's' then
      local name, sid, data = raw:match('^s:%w+:([^:]+):(%d+%-%d+):({.+})')
      local r = { ownerID = pid(sid), serverVehicleString = sid, isSpawned = false, gameVehicleID = -1, ownerName = name }
      recs[sid] = r
      if settings.getValue('enableSpawnQueue') then
        UI.showNotification = UI.showNotification
        r.spawnQueue = { playerNickname = name, serverVehicleID = sid, data = data }
      else
        local d = jsonDecode(data)
        nextGid = nextGid + 1
        car(nextGid, d.pos[1], d.pos[2])
        r.isSpawned, r.gameVehicleID = true, nextGid
        spawned[#spawned + 1] = { sid = sid, d = d }
      end
    elseif code == 'c' then edits[#edits + 1] = raw
    elseif code == 'd' then recs[raw:match('%d+%-%d+')] = nil end
  end,
}
positionGE = { handle = function(raw) moved[#moved + 1] = raw end }
local rawNodes = 0
nodesGE = { handle = function() rawNodes = rawNodes + 1 end }

local M = require('ticino/mp')
local C, D, H = require('ticino/mpcars'), require('ticino/mpdamage'), require('ticino/simhold')
ticino_mp = M
local function run(s) for _ = 1, math.floor(s * 20 + 0.5) do M.onUpdate(0.05) end end
local function pos(sid, x, y, v) positionGE.handle(string.format('p:%s:{"pos":[%f,%f,300],"rot":[0,0,0,1],"vel":[%s,0,0],"rvel":[0,0,0]}', sid, x, y, v or '0')) end
local function follow(s, sid, x, y) for _ = 1, s * 10 do pos(sid, x, y) run(0.1) end end

local me = car(1, 0, 0)
player = 1
recs['1-0'] = { ownerID = 1, serverVehicleString = '1-0', isLocal = true, isSpawned = true, gameVehicleID = 1 }

-- alone: nothing of ours is on, the game's own pause is used
session = false
run(1)
check(not M.online() and #sent == 0 and H.authority() == simTimeAuthority, 'nothing outside a session')
session = true
run(0.1)
check(M.online() and gameplay_playmodeMarkers.validPlaymodeMarkersStates.multiplayer, 'on in a session, with the time trials')
local first = jsonDecode(sent[1][2])
check(sent[1][1] == 'ticinoPose' and first.joined and first.x == 0 and first.h == 0, 'the first pose asks for the others')
run(2.1)
check(#sent == 2 and not jsonDecode(sent[2][2]).joined, 'the next pose does not')

-- a near car is spawned at once, a far one is kept until it is near, at its latest place with its latest edit
MPVehicleGE.handle('s:USER:ann:2-0:{"jbm":"pickup","pos":[100,0,300],"rot":[0,0,0,1]}')
check(#spawned == 1 and recs['2-0'].isSpawned, 'near: spawned')
MPVehicleGE.handle('s:USER:bob:3-0:{"jbm":"pickup","pos":[20000,0,300],"rot":[0,0,0,1]}')
check(#spawned == 1 and recs['3-0'].ticinoKept and recs['3-0'].spawnQueue == nil, 'far: kept')
check(settings.getValue('enableSpawnQueue') == false, 'the settings are as they were')
MPVehicleGE.handle('c:3-0:{"jbm":"etk800","pos":[1,1,1]}')
follow(3, '3-0', 3500, 0)
check(#spawned == 1 and #edits == 0, 'between NEAR_M and FAR_M: still kept')
follow(1, '3-0', 2500, 40)
check(#spawned == 2 and spawned[2].d.jbm == 'etk800' and spawned[2].d.pos[1] == 2500, 'near: spawned where it is now, as edited')
-- a kept car that leaves goes the way of a queued one
MPVehicleGE.handle('s:USER:cat:4-0:{"jbm":"pickup","pos":[20000,0,300],"rot":[0,0,0,1]}')
MPVehicleGE.handle('d:4-0')
check(recs['4-0'] == nil, 'a kept car removed')
-- a far one in BeamMP's own queue is taken from it
queueSetting = true
recs['5-0'] = { ownerID = 5, serverVehicleString = '5-0', isSpawned = false, gameVehicleID = -1,
  spawnQueue = { playerNickname = 'dan', data = '{"pos":[9000,0,300]}' } }
run(0.6)
check(recs['5-0'].ticinoKept and not recs['5-0'].spawnQueue, 'taken off the queue')
recs['5-0'], queueSetting = nil, false

-- ground: floats outside the window and over a bridge that is not there, falls to its wheels again
local ann, bob = cars[recs['2-0'].gameVehicleID], cars[recs['3-0'].gameVehicleID]
run(0.6)
check(bob.g == 0 and ann.g == nil, 'no terrain 2.5 km away: floats; near: untouched')
bob.p = vec3(300, 0, 300)
follow(0.6, '3-0', 300, 0)
check(bob.g == 0, 'one check is not enough')
follow(1, '3-0', 300, 0)
check(bob.g == -9.81, 'gravity back over solid ground')
bob.p, bob.v = vec3(480, 0, 300), vec3(30, 0, 0)
run(0.6)
check(bob.g == 0, 'towards a bridge that is not there: floats before it')
bridge = true
run(1.6)
check(bob.g == -9.81, 'the bridge came')
bridge = false
bob.p, bob.v = vec3(300, 0, 300), vec3(0, 0, 0)

-- packets
local n = #moved
positionGE.handle('p:2-0:{"pos":[NaN,0,0]}')
positionGE.handle('p:2-0:{"pos":[-nan(ind),0,0]}')
check(#moved == n, 'not a number: dropped')
pos('2-0', 100, 0, '90000')
check(#moved == n + 1 and jsonDecode(moved[#moved]:match('{.*')).vel[1] == 0, 'an impossible speed is zero')

-- switched off far away, its packets and its edits wait, back on when it has come near
follow(1, '2-0', 9000, 0)
n = #moved
pos('2-0', 9000, 0)
MPVehicleGE.handle('c:2-0:{"jbm":"covet"}')
check(ann.active == 0 and #moved == n and recs['2-0'].hideNametag and #edits == 0, 'far: off')
follow(1, '2-0', 1000, 0)
check(ann.active == 0, 'near: not at once')
follow(2, '2-0', 1000, 0)
check(ann.active == 1 and not recs['2-0'].hideNametag and #edits == 1, 'near for 2 s: on, with its edit')
ann.p = vec3(100, 0, 300)

-- our own second car, parked, when we drive away; a traffic car that drives is not held over the bridge's cell
local own2 = car(2, 520, 0)
recs['1-1'] = { ownerID = 1, serverVehicleString = '1-1', isLocal = true, isSpawned = true, gameVehicleID = 2 }
bridge = true
run(1)
check(own2.g == nil, 'parked on the bridge')
bridge = false
run(1)
check(own2.g == 0 and own2.stopped, 'the bridge goes: held')
bridge = true
run(1)
check(own2.g == -9.81, 'the bridge again: let go')
own2.v = vec3(15, 0, 0)
run(1)
bridge, own2.g = false, nil
run(1)
check(own2.g == nil, 'a car that drives goes on over the terrain')

-- the streamer's pause in a session holds our car only, also after a reset gave it gravity again
paused = false
H.authority().pause(true)
check(not paused and me.g == 0 and H.authority().getPause(), 'our car held, the game goes on')
me.g = -9.81
for _ = 1, 10 do H.frame(0.05) end
check(me.g == 0, 'held again')
H.authority().pause(false)
check(me.g == -9.81 and not H.authority().getPause(), 'let go')
-- in another player's car: that one is not held
player = recs['2-0'].gameVehicleID
ann.g = nil
H.authority().pause(true)
check(ann.g == nil and H.held(), 'another player\'s car is not ours to hold')
player = 1
for _ = 1, 10 do H.frame(0.05) end
check(me.g == 0, 'back in ours: held')
session = false                                   -- (the session ends meanwhile)
H.authority().pause(false)
check(me.g == -9.81 and H.authority() == simTimeAuthority, 'let go after the session')
session = true

-- the others on the map, going to one, the way in
package.loaded['ticino/landings'].ready = function() return true end
package.loaded['ticino/landings'].nearest = function(x, y) return { x = math.floor(x / 40 + 0.5) * 40, y = 0, z = 299, h = 0, d = 1 } end
local clockSet
ticino_lights = { setClock = function(t) clockSet = t end }
handlers.ticinoPlayers('{"t":77,"p":{"1":{"x":0,"y":0,"z":0,"name":"me"},"3":{"x":8000,"y":0,"z":300,"h":90,"name":"bob"},"9":{"x":"a"}}}')
check(#M.others() == 1 and M.others()[1].name == 'bob' and clockSet == 77, 'the others on the map, one clock for the lights')
check(M.goTo('3').ok and teleported.x == 7960, 'beside the other player, behind them, not on them')
check(not M.goTo('8').ok, 'nobody there')
teleported = nil
handlers.ticinoGoTo('{"x":5000,"y":0,"z":300,"h":0}')
check(teleported and teleported.x == 5000, 'taken to the others')
teleported = nil
handlers.ticinoGoTo('{"x":1000,"y":0,"z":300,"h":0}')
check(not teleported, 'once')
handlers.ticinoPlayers('not json')
check(#M.others() == 1, 'a broken message changes nothing')

-- the time of day
local tod = { time = 0, play = false }
core_environment.getTimeOfDay = function() return tod end
core_environment.setTimeOfDay = function(t) tod = t; tod.n = (tod.n or 0) + 1 end
handlers.ticinoTime('{"hours":18,"speed":1}')
check(tod.time == 0.25 and tod.play and tod.dayLength == 86400, '18:00')
handlers.ticinoTime('{"hours":18.05,"speed":1}')
check(tod.n == 1, 'near enough: left alone')

-- the map's page: no pause in a session, the players in the state
extensions, scenetree = {}, {}
local W = require('ticino/worldmap')
ticino_worldmap = W
guihooks = { trigger = function() end }
W.openMap()
check(not paused and #W.uiState().players == 1, 'the map does not stop the game')
W.close()

-- a mission's end gives BeamMP its game state back
local set
core_gamestate = { state = { state = 'freeroam', appLayout = 'freeroam' }, setGameState = function(a) set = a end }
M.onGameStateUpdate(core_gamestate.state)
run(0.1)
check(set == 'multiplayer', 'the state after a mission')

-- dents: ours go out when somebody is near and they change; theirs wait until the car is out of sight
me.p, me.cmds, camera = vec3(0, 0, 300), {}, vec3(0, 0, 300)
local function count(o, what) local k = 0 for _, c in ipairs(o.cmds) do if c:find(what, 1, true) then k = k + 1 end end return k end
handlers.ticinoPlayers('{"p":{"3":{"x":100,"y":0,"z":300,"name":"bob"}}}')
map.objects[1] = { damage = 0 }
run(1)
check(count(me, 'sendNodes') == 0, 'nothing to tell')
map.objects[1].damage = 900
run(1)
check(count(me, 'sendNodes') == 0, 'not while it changes')
run(2)
check(count(me, 'sendNodes') == 1, 'our dents once')
local bid = recs['3-0'].gameVehicleID
bob.p, bob.cmds, map.objects[bid] = vec3(50, 0, 300), {}, { damage = 0 }
nodesGE.handle('n:3-0:{"beams":{"4":[1.5,true,0]},"nodes":{}}')
run(1)
check(rawNodes == 0 and count(bob, 'applyDamage') == 0, 'in sight: as this game made it')
bob.p = vec3(300, 0, 300)
run(1)
check(count(bob, 'applyDamage') == 1 and count(bob, '1.5,true') == 1, 'out of sight: its owner\'s damage')
D.startMorph(bid)
run(4)
check(count(bob, 'ticinoMorph then ticinoMorph') == D.MORPH_STEPS, 'the dents grow in')
D.afterReset(bid)
run(1)
check(count(bob, 'applyDamage') == 2, 'again after a repair')
-- (the vehicle's code is Lua that compiles)
for _, code in ipairs({ D.DAMAGE_VE, D.APPLY_VE, (D.REPAIR_VE:gsub('%%s', function() return '"{}"' end)) }) do assert(loadstring(code)) end
for _, c in ipairs(bob.cmds) do assert(loadstring(c)) end

-- the end: everything back
follow(1, '2-0', 9000, 0)
check(ann.active == 0, 'off again')
bob.p = vec3(5000, 0, 300)
run(0.6)
running = false                                    -- (the level ends)
run(0.1)
check(ann.active == 1 and bob.g == -9.81 and not M.online(), 'given back')
check(gameplay_playmodeMarkers.validPlaymodeMarkersStates.multiplayer == nil, 'the markers\' states as they were')
n = #moved
pos('2-0', 9000, 0)
check(#moved == n + 1, 'BeamMP\'s packets untouched outside')
for _, l in ipairs(logs) do check(l:sub(1, 1) == 'I', l) end
