-- BeamMP: the other players' cars (module of ticino_mp). The Ticino has one world frame for everybody, so BeamMP's
-- places are right as they come; what is missing is the ground. Every game holds only the terrain window round its own
-- car (1.5 km) and the collision cells of bridges, walls and roads nearest to it.
--   * a car farther than FAR_M is not spawned here (each spawn froze BeamNG.Earth's players 0.5-4 s): its spawn is kept
--     on BeamMP's own record and handed back within NEAR_M; one that is spawned already is switched off meanwhile;
--   * a car with no solid ground here floats: gravity off, BeamMP's packets move it, gravity back over solid ground;
--   * our own parked cars left behind are held the same way, or they would fall out of the world for everybody;
--   * a position packet with a number that is none is dropped, an impossible speed is zeroed.
-- After BeamNG.Earth's mpdefer.lua, mpsession.lua and mpanchor.lua (MIT, THIRD_PARTY.md). BeamMP's files are not
-- changed: its positionGE.handle and MPVehicleGE.handle are wrapped at run time.

local simhold = require('ticino/simhold')

local M = {}

M.FAR_M = 4000              -- a car beyond this is not spawned, or switched off ...
M.NEAR_M = 3000             -- ... until it is this near (40 s at two cars' motorway speed)
M.FRESH_S = 5               -- a packet tells where a car is this long
M.SETTLE_S = 2              -- a car switched off comes back once its packets have come this long from near
M.UNKNOWN_S = 20            -- our own place not known yet: spawns wait this long at most
M.MAX_SPEED = 2000          -- m/s
M.AHEAD_S = 0.7             -- the ground is looked at this far ahead too
M.HALF_M = 2.5              -- and this far round the car's middle
M.LAND_CHECKS = 2           -- solid in this many checks: gravity back
M.CALM_MS = 1               -- (m/s) our own car slower than this over its last solid ground was parked

local clock = 0
local on = false
local place = nil           -- { x, y }: where this player's world is
local seen = {}             -- server vehicle id -> { x, y, z, rot, t, near = since }
local owners = {}           -- server player id -> { x, y, z } (ticino_mp: the plugin's list)
local off = {}              -- game vehicle id -> server vehicle id: switched off here
local offSid = {}           -- the same by server vehicle id
local floating = {}         -- game vehicle id -> checks over solid ground
local parked = {}           -- our own: game vehicle id -> held
local calm = {}             -- our own: game vehicle id -> it stood still over its last solid ground
local wrappedPos, wrappedVeh, vehHandle = nil, nil, nil
local stats = { kept = 0, spawned = 0, dropped = 0, fast = 0, switchedOff = 0, floated = 0 }

M.onBack = function() end   -- (mpdamage: a car switched on again takes its owner's damage anew)

-- ---------------------------------------------------------------- pure
local function finite(v) return type(v) == 'number' and v == v and v > -math.huge and v < math.huge end

-- A decoded position packet: usable, changed (its speeds were impossible and are zero now)
function M.sanitize(d)
  if type(d) ~= 'table' then return false end
  for _, k in ipairs({ 'pos', 'vel', 'rvel', 'rot' }) do
    local t = d[k]
    if t ~= nil then
      if type(t) ~= 'table' then return false end
      for i = 1, k == 'rot' and 4 or 3 do if not finite(t[i]) then return false end end
    end
  end
  local v = d.vel
  if v and v[1] ^ 2 + v[2] ^ 2 + v[3] ^ 2 > M.MAX_SPEED ^ 2 then
    d.vel = { 0, 0, 0 }
    if d.rvel then d.rvel = { 0, 0, 0 } end
    return true, true
  end
  return true, false
end

-- A vehicle packet's code, server vehicle id, data, role, name (BeamMP's own patterns; other codes: the code only)
function M.parse(raw)
  if type(raw) ~= 'string' then return nil end
  local code, rest = raw:sub(1, 1), raw:sub(3)
  if code == 's' then
    local role, name, sid, data = rest:match('^(%w+)%:([%g%s]+)%:(%d+%-%d+)%:({.+})')
    if sid then return code, sid, data, role, name end
  elseif code == 'c' or code == 'p' then
    local sid, data = rest:match(code == 'c' and '^(%d+%-%d+)%:({.+})' or '^(%d+%-%d+)%:(%[.+%])')
    if sid then return code, sid, data end
  elseif code == 'd' then
    return code, rest:match('^(%d+%-%d+)$')
  end
  return code
end

-- An edit put into a kept spawn: all but the place and the ids
function M.merge(spawn, edit)
  for k, v in pairs(edit) do if k ~= 'pos' and k ~= 'rot' and k ~= 'vid' then spawn[k] = v end end
  return spawn
end

-- ---------------------------------------------------------------- BeamMP
local function mpv()
  local v = rawget(_G, 'MPVehicleGE')
  return type(v) == 'table' and v or nil
end

local function records()
  local v = mpv()
  local ok, t = pcall(function() return v.getVehicles() end)
  return ok and type(t) == 'table' and t or {}
end

function M.vehicle(gid)
  local get = rawget(_G, 'getObjectByID')
  local o = get and gid and get(gid)
  return o and o.setActive and o or nil
end

local function pidOf(sid) return tostring(sid):match('^(%d+)%-') end

local function myPid()
  local ok, id = pcall(function() return MPConfig.getPlayerServerID() end)
  return ok and id ~= nil and tostring(id) or nil
end
M.myPid = myPid

local function decode(s)
  local ok, d = pcall(jsonDecode, s)
  return ok and type(d) == 'table' and d or nil
end

local function encode(t)
  local ok, s = pcall(jsonEncode, t)
  return ok and type(s) == 'string' and s or nil
end

-- The spawned cars of the others: game vehicle id -> server vehicle id; and our own: game vehicle id -> true
function M.cars()
  local others, own = {}, {}
  local v = mpv()
  for sid, r in pairs(records()) do
    local gid = type(r) == 'table' and r.isSpawned ~= false and tonumber(r.gameVehicleID)
    if gid and gid > 0 then
      if r.isLocal or (v.isOwn and v.isOwn(gid)) then own[gid] = true
      else others[gid] = tostring(r.serverVehicleString or sid) end
    end
  end
  return others, own
end

local function dist(p) return place and p and math.sqrt((p.x - place.x) ^ 2 + (p.y - place.y) ^ 2) or nil end

-- Where a car is, by its own fresh packets, else its owner, else what is given (its spawn's place); and its last packet
local function whereIs(sid, spawnPos)
  local s = seen[sid]
  if s and clock - s.t <= M.FRESH_S then return s, s end
  return owners[pidOf(sid)] or spawnPos or s, s
end

local function spawnPos(dec)
  local p = dec and dec.pos
  local x, y = type(p) == 'table' and (tonumber(p[1]) or tonumber(p.x)), type(p) == 'table' and (tonumber(p[2]) or tonumber(p.y))
  return x and y and { x = x, y = y } or nil
end

-- ---------------------------------------------------------------- position packets
local function wrapPositions()
  local pg = rawget(_G, 'positionGE')
  if type(pg) ~= 'table' or type(pg.handle) ~= 'function' or pg == wrappedPos then return end
  local orig = pg.handle
  pg.handle = function(raw)
    if not on then return orig(raw) end
    local sid, data = tostring(raw):match('^p%:(%d+%-%d+)%:({.*})')
    if not sid then return orig(raw) end
    local d = decode(data)
    local good, changed = M.sanitize(d)            -- (no JSON at all: "nan" from a car whose physics blew up)
    if not good then stats.dropped = stats.dropped + 1 return end
    local p = d.pos
    if p then
      local s = seen[sid] or {}
      seen[sid] = s
      s.x, s.y, s.z, s.rot, s.t = p[1], p[2], p[3], d.rot, clock
      local m = dist(s)
      if m and m <= M.NEAR_M then s.near = s.near or clock else s.near = nil end
    end
    if offSid[sid] then return end              -- (switched off here: nothing to move)
    if changed then
      stats.fast = stats.fast + 1
      local text = encode(d)
      if text then raw = 'p:' .. sid .. ':' .. text end
    end
    return orig(raw)
  end
  wrappedPos = pg
end

-- ---------------------------------------------------------------- spawns kept
local function nametag(gid, hide)
  local ok, r = pcall(function() return mpv().getVehicleByGameID(gid) end)
  if ok and type(r) == 'table' then r.hideNametag = hide or nil end
end

-- BeamMP's handler with its own spawn queue switched on for this one call: the car becomes a record that BeamMP knows
-- and does not spawn. Its notice and its count of the queue are left out.
local function queued(raw)
  local s, ui = rawget(_G, 'settings'), rawget(_G, 'UI')
  if type(s) ~= 'table' or type(s.getValue) ~= 'function' then vehHandle(raw) return false end
  local rawGet, get, saved = rawget(s, 'getValue'), s.getValue, {}
  rawset(s, 'getValue', function(k, ...)
    if k == 'enableSpawnQueue' then return true end
    if k == 'queueSkipUnicycle' then return false end
    return get(k, ...)
  end)
  for _, k in ipairs({ 'showNotification', 'updateQueue' }) do
    if type(ui) == 'table' and type(ui[k]) == 'function' then
      saved[k] = { rawget(ui, k) }
      rawset(ui, k, function() end)
    end
  end
  local ok, err = pcall(vehHandle, raw)
  rawset(s, 'getValue', rawGet)
  for k, v in pairs(saved) do rawset(ui, k, v[1]) end
  if not ok then error(err, 0) end
  return true
end

-- A spawn in BeamMP's queue taken off it (it would spawn the car as soon as we stand still)
local function keep(sid, r, role)
  local q = r.spawnQueue
  if type(q) ~= 'table' or type(q.data) ~= 'string' then return false end
  local json, e = q.data, type(r.editQueue) == 'string' and decode(r.editQueue)
  if e then
    local s = decode(json)
    json = s and encode(M.merge(s, e)) or json
  end
  r.spawnQueue, r.editQueue = nil, nil
  r.ticinoKept = { json = json, role = role or 'USER', name = tostring(q.playerNickname or r.ownerName or 'player'), t = clock }
  r.hideNametag = true
  stats.kept = stats.kept + 1
  log('I', 'ticino', 'BeamMP: car ' .. sid .. ' is far: not spawned here')
  return true
end

local function giveBack(sid, r, s)
  local k = r.ticinoKept
  r.ticinoKept, r.hideNametag, r.remoteVehID = nil, nil, nil
  if not k or not vehHandle then return end
  local json, dec = k.json, s and decode(k.json)
  if dec then
    dec.pos = { s.x, s.y, s.z or 0 }
    if type(s.rot) == 'table' then dec.rot = { s.rot[1], s.rot[2], s.rot[3], s.rot[4] } end
    json = encode(dec) or json
  end
  stats.spawned = stats.spawned + 1
  log('I', 'ticino', 'BeamMP: car ' .. sid .. ' is near: spawned')
  vehHandle('s:' .. k.role .. ':' .. k.name .. ':' .. sid .. ':' .. json)
end

local function wrapVehicles()
  local v = mpv()
  local s = rawget(_G, 'settings')
  if not v or v == wrappedVeh or type(v.handle) ~= 'function' or type(v.getVehicles) ~= 'function'
    or type(s) ~= 'table' or type(s.getValue) ~= 'function' then return end
  local orig = v.handle
  vehHandle, wrappedVeh = orig, v
  v.handle = function(raw)
    if not on then return orig(raw) end
    local code, sid, data, role, name = M.parse(raw)
    local mine = myPid()
    if not sid or not mine or pidOf(sid) == mine then return orig(raw) end
    local r = records()[sid]
    r = type(r) == 'table' and r or nil
    if r and r.isLocal then return orig(raw) end
    local k = r and r.ticinoKept
    if code == 's' then
      if k then k.json, k.role, k.name = data, role, name return end
      if r and r.isSpawned ~= false then return orig(raw) end
      local m = dist((whereIs(sid, spawnPos(decode(data)))))
      if m and m <= M.FAR_M then return orig(raw) end
      if not queued(raw) then return end
      r = records()[sid]
      if type(r) == 'table' and not r.isLocal and r.isSpawned == false then keep(sid, r, role) end
      return
    elseif code == 'c' then
      if k then
        local sp, e = decode(k.json), decode(data)
        if sp and e then k.json = encode(M.merge(sp, e)) or k.json return end
      elseif r and offSid[sid] then
        r.ticinoEdit = raw                        -- (built when the car is on again; the latest one counts)
        return
      end
    elseif code == 'p' and k then
      local sp, paints = decode(k.json), decode(data)
      if sp and paints then
        sp.vcf = type(sp.vcf) == 'table' and sp.vcf or {}
        sp.vcf.paints = paints
        k.json = encode(sp) or k.json
      end
    elseif code == 'd' then
      if k then
        -- (back into BeamMP's queue first: it takes a queued car away as its own)
        r.spawnQueue = { playerNickname = k.name, serverVehicleID = sid, data = k.json }
        r.ticinoKept = nil
      end
      if r then r.ticinoEdit = nil end
      seen[sid] = nil
    end
    return orig(raw)
  end
end

-- the kept spawns that are due, and far ones BeamMP queued by itself
local function stepKept()
  local due = {}
  for sid, r in pairs(records()) do
    if type(r) == 'table' and not r.isLocal then
      local k = r.ticinoKept
      if k and r.isSpawned ~= false then
        r.ticinoKept, r.hideNametag = nil, nil
      elseif k then
        local w, s = whereIs(sid, spawnPos(decode(k.json)))
        local m = dist(w)
        if m and m <= M.NEAR_M or not m and clock - k.t > M.UNKNOWN_S then due[#due + 1] = { sid, r, s } end
      elseif r.spawnQueue and r.isSpawned == false then
        local m = dist((whereIs(sid, spawnPos(decode(r.spawnQueue.data)))))
        if m and m > M.FAR_M then keep(sid, r) end
      end
    end
  end
  for _, d in ipairs(due) do                       -- (a spawn writes into the table of the loop above)
    local ok, err = pcall(giveBack, d[1], d[2], d[3])
    if not ok then log('E', 'ticino', 'BeamMP: spawn of car ' .. d[1] .. ': ' .. tostring(err)) end
  end
end

-- ---------------------------------------------------------------- far cars switched off
local function switchOn(gid, sid)
  off[gid], offSid[sid] = nil, nil
  nametag(gid, false)
  local veh = M.vehicle(gid)
  if veh then
    veh:setActive(1)
    -- as freshly spawned: its physics and BeamMP's smoothing are of the place it was switched off at
    veh:queueLuaCommand('obj:requestReset(RESET_PHYSICS) if positionVE and positionVE.onReset then positionVE.onReset() end')
    M.onBack(gid)
  end
  local r = records()[sid]
  local edit = type(r) == 'table' and r.ticinoEdit
  if edit then
    r.ticinoEdit = nil
    if vehHandle then pcall(vehHandle, edit) end
  end
end

local function stepFar(others, mineGid)
  for gid, sid in pairs(off) do
    local s = seen[sid]
    if others[gid] ~= sid then off[gid], offSid[sid] = nil, nil
    elseif gid == mineGid or (s and s.near and clock - s.near >= M.SETTLE_S and clock - s.t <= M.FRESH_S) then
      switchOn(gid, sid)
    end
  end
  for gid, sid in pairs(others) do
    if not off[gid] and gid ~= mineGid then
      local s, veh = seen[sid], M.vehicle(gid)
      local p = s and clock - s.t <= M.FRESH_S and s or veh and veh:getPosition()
      local m = dist(p)
      if veh and m and m > M.FAR_M then
        veh:setActive(0)
        nametag(gid, true)
        off[gid], offSid[sid], floating[gid] = sid, true, nil
        if s then s.near = nil end
        stats.switchedOff = stats.switchedOff + 1
        log('I', 'ticino', string.format('BeamMP: car %s is %.1f km away: switched off here', sid, m / 1000))
      end
    end
  end
end

-- ---------------------------------------------------------------- ground
-- Is the ground solid in this game under the car at p that goes with v?
function M.solidUnder(ground, p, v)
  local h = M.HALF_M
  for i = 0, 1 do
    local x, y = p.x + v.x * M.AHEAD_S * i, p.y + v.y * M.AHEAD_S * i
    if not (ground.solid(x - h, y - h) and ground.solid(x + h, y - h) and ground.solid(x - h, y + h)
      and ground.solid(x + h, y + h)) then return false end
  end
  return true
end

local function stepFloat(others, ground)
  for gid in pairs(others) do
    local veh = not off[gid] and M.vehicle(gid)
    if veh then
      if not M.solidUnder(ground, veh:getPosition(), veh:getVelocity()) then
        if not floating[gid] then stats.floated = stats.floated + 1 end
        floating[gid] = 0
        veh:queueLuaCommand('obj:setGravity(0)')   -- (every time: a reset or the weather gives it back)
      elseif floating[gid] then
        floating[gid] = floating[gid] + 1
        if floating[gid] >= M.LAND_CHECKS then
          floating[gid] = nil
          simhold.letGo(veh)
        end
      end
    end
  end
  for gid in pairs(floating) do if not others[gid] then floating[gid] = nil end end
end

-- our own cars but the one we drive: AI cars go on over the terrain where only the bridges' cells are missing
local function stepOwn(own, mineGid, ground)
  for gid in pairs(own) do
    local veh = M.vehicle(gid)
    if gid == mineGid then
      if parked[gid] and not simhold.held() then
        parked[gid] = nil
        if veh then simhold.letGo(veh) end
      end
      calm[gid] = nil
    elseif veh and not (veh.getActive and not veh:getActive()) then
      local p, v = veh:getPosition(), veh:getVelocity()
      local solid = M.solidUnder(ground, p, { x = 0, y = 0 })
      if solid then
        calm[gid] = v.x ^ 2 + v.y ^ 2 + v.z ^ 2 < M.CALM_MS ^ 2
        if parked[gid] then
          parked[gid] = nil
          simhold.letGo(veh)
        end
      elseif parked[gid] or calm[gid] or not ground.inWindow(p.x, p.y, M.HALF_M) then
        parked[gid] = true
        simhold.stopCar(veh)
      end
    end
  end
  for _, t in ipairs({ parked, calm }) do for gid in pairs(t) do if not own[gid] then t[gid] = nil end end end
end

-- ---------------------------------------------------------------- called by ticino_mp
function M.install() wrapPositions(); wrapVehicles() end

function M.setPlace(x, y) place = x and { x = x, y = y } or nil end
function M.setOwners(t) owners = t end
function M.tick(dt) clock = clock + (dt or 0) end
function M.start() on = true end

-- every CHECK_S. ground: { solid(x, y), inWindow(x, y, margin) } or nil (none yet: the level is starting)
function M.check(ground)
  local others, own = M.cars()
  local veh = rawget(_G, 'getPlayerVehicle') and getPlayerVehicle(0)
  local mineGid = veh and veh:getID()
  stepKept()
  stepFar(others, mineGid)
  if ground then
    stepFloat(others, ground)
    stepOwn(own, mineGid, ground)
  end
  return others, own
end

function M.isOff(gid) return off[gid] ~= nil end
function M.lastSeen(sid) return seen[sid] end

function M.status()
  local n = { off = 0, floating = 0, parked = 0, kept = 0 }
  for _ in pairs(off) do n.off = n.off + 1 end
  for _ in pairs(floating) do n.floating = n.floating + 1 end
  for _ in pairs(parked) do n.parked = n.parked + 1 end
  for _, r in pairs(records()) do if type(r) == 'table' and r.ticinoKept then n.kept = n.kept + 1 end end
  n.total = stats
  return n
end

function M.stop()
  if not on then return end
  on, place = false, nil
  for gid in pairs(off) do
    local veh = M.vehicle(gid)
    if veh then veh:setActive(1) end
    nametag(gid, false)
  end
  for _, t in ipairs({ floating, parked }) do
    for gid in pairs(t) do
      local veh = M.vehicle(gid)
      if veh then simhold.letGo(veh) end
    end
  end
  seen, owners, off, offSid, floating, parked, calm = {}, {}, {}, {}, {}, {}, {}
end

return M
