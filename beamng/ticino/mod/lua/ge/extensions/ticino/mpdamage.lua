-- BeamMP: dents of the other players' cars (module of ticino_mp). BeamMP sends the parts that break off, not the dents,
-- and two cars that hit each other are worked out by every game on its own, so the copies end up different. Each player
-- sends the damage of their own cars (only the beams broken or bent) on BeamMP's full-damage message, when somebody
-- within NEAR_M comes or the damage has changed; the others put it on their copies once those are out of sight
-- (SYNC_FAR_M: a crash seen here stays as this game made it). A copy with more broken than its owner's is reset first.
-- From BeamNG.Earth's mpsession.lua (MIT, THIRD_PARTY.md), with its measurements: the rest lengths put on in one step
-- broke 159 beams of a wrecked pickup more, grown in over 60 frames 39; BeamMP's own applyNodes calls a function that
-- the game renamed in 0.40, so it is never let through.

local M = {}

M.STEP = 50                 -- the game's damage figure (map.objects[id].damage)
M.SETTLE_S = 2
M.NEAR_M = 2000
M.SYNC_FAR_M = 150
M.SYNC_RANGE_M = 1000
M.COPY_SETTLE_S = 4
M.REPAIR_FRAMES = 3
M.MORPH_STEPS = 60
M.MAX_BYTES = 400000        -- a longer message is not put on a car

local wrapped, cars = nil, nil
local bySid, state, copies, morphs, sent, since, members = {}, {}, {}, {}, {}, {}, {}
local stats = { sent = 0, applied = 0, repaired = 0 }
M.stats = stats

local ME = "local m = package.loaded['ticino/mpdamage'] if m then m."

local DAMAGE_VE = [[local s = { nodes = {}, beams = {} } local nodes = v.data.nodes or {} ]]
  .. [[for _, b in pairs(v.data.beams) do local c = b.cid local br, df = obj:beamIsBroken(c), obj:getBeamDeformation(c) ]]
  .. [[local bent = df > 0.001 if not br and not bent then local n1, n2 = nodes[b.id1], nodes[b.id2] ]]
  .. [[if n1 and n2 and n1.pos and n2.pos then bent = math.abs(obj:getBeamRestLength(c) - (n1.pos - n2.pos):length()) > 0.002 end end ]]
  .. [[if br or bent then ]]
  .. [[s.beams[tostring(c + 1)] = { math.floor(obj:getBeamRestLength(c) * 1000 + 0.5) / 1000, br, math.floor(df * 1000 + 0.5) / 1000 } end end ]]
  .. [[obj:queueGameEngineLua("nodesGE.sendNodes('" .. jsonEncode(s) .. "', " .. obj:getID() .. ")")]]

-- the owner's damage on a copy: what is broken at once, the dents by ticinoMorph over the next frames (rawset: a new
-- global in vehicle Lua logs a warning with a stack trace)
local APPLY_VE = [[local function applyDamage(d) if type(d) ~= 'table' then return end local l0 = {} ]]
  .. [[for cid, b in pairs(d.beams or {}) do local c = tonumber(cid) - 1 ]]
  .. [[if b[2] == true then if not obj:beamIsBroken(c) then obj:breakBeam(c) beamstate.beamBroken(c, 1) end ]]
  .. [[elseif not obj:beamIsBroken(c) then l0[c] = obj:getBeamRestLength(c) end end ]]
  .. [[rawset(_G, 'ticinoDmg', { beams = d.beams or {}, l0 = l0 }) ]]
  .. [[obj:queueGameEngineLua("]] .. ME .. [[startMorph(" .. obj:getID() .. ") end") end ]]
  .. [[rawset(_G, 'ticinoMorph', function(f) local s = rawget(_G, 'ticinoDmg') if not s then return end ]]
  .. [[local deformed = beamstate.onBeamDeformed or beamstate.beamDeformed ]]
  .. [[for cid, b in pairs(s.beams) do local c = tonumber(cid) - 1 local l0 = s.l0[c] ]]
  .. [[if l0 and not obj:beamIsBroken(c) then obj:setBeamLength(c, l0 + (b[1] - l0) * f) ]]
  .. [[if f >= 1 and b[3] > 0 and deformed then deformed(c, b[3]) end end end ]]
  .. [[if f >= 1 then rawset(_G, 'ticinoDmg', nil) end end) ]]

-- %s: the owner's state; the car's own broken beams that are not in it: a reset first
local REPAIR_VE = APPLY_VE .. [[local ok, d = pcall(jsonDecode, %s) local extra = 0 ]]
  .. [[if ok and type(d) == 'table' and type(d.beams) == 'table' then for _, b in pairs(v.data.beams) do ]]
  .. [[if obj:beamIsBroken(b.cid) then local s = d.beams[tostring(b.cid + 1)] or d.beams[b.cid + 1] ]]
  .. [[if not (type(s) == 'table' and s[2] == true) then extra = extra + 1 end end end ]]
  .. [[if extra > 0 then obj:requestReset(RESET_PHYSICS) obj:queueGameEngineLua("]] .. ME
  .. [[afterReset(" .. obj:getID() .. ") end") else applyDamage(d) end end]]
local PUT_VE = APPLY_VE .. [[local ok, d = pcall(jsonDecode, %s) if ok then applyDamage(d) end]]
M.DAMAGE_VE, M.APPLY_VE, M.REPAIR_VE = DAMAGE_VE, APPLY_VE, REPAIR_VE

local NONE = '{"beams":{},"nodes":{}}'      -- nothing heard of the owner's car: it has no damage to speak of

local function put(code, json) return (code:gsub('%%s', function() return string.format('%q', json) end)) end

local function d2(p, q) return (p.x - q.x) ^ 2 + (p.y - q.y) ^ 2 + (p.z - q.z) ^ 2 end

local function camera()
  local c = rawget(_G, 'core_camera')
  return c and c.getPosition and c.getPosition() or nil
end

local function damageOf(gid)
  local m = rawget(_G, 'map')
  local o = m and m.objects and m.objects[gid]
  return o and tonumber(o.damage)
end

local function isNear(gid, cam)
  local veh = cam and cars.vehicle(gid)
  return veh ~= nil and d2(veh:getPosition(), cam) < M.SYNC_FAR_M ^ 2
end

function M.init(c)
  cars = c
  c.onBack = function(gid) if state[gid] then copies[gid] = { stale = true } end end
end

-- BeamMP's full-damage message of another player's car: kept, never put on by BeamMP itself
function M.install()
  local ng = rawget(_G, 'nodesGE')
  if type(ng) ~= 'table' or type(ng.handle) ~= 'function' or ng == wrapped then return end
  local orig = ng.handle
  ng.handle = function(raw)
    local sid, data = tostring(raw):match('^n%:(%d+%-%d+)%:(.*)')
    if not M.on or not sid then return orig(raw) end
    if #data <= M.MAX_BYTES then bySid[sid] = data end
  end
  wrapped = ng
end

-- Pure: does our car's damage go out now? -> send, seconds it has differed
function M.due(newcomer, damage, last, differs, dt)
  local change = math.abs((damage or 0) - (last or 0)) >= M.STEP
  if newcomer then return change or (damage or 0) >= M.STEP, 0 end
  if not damage or not change then return false, 0 end
  differs = (differs or 0) + dt
  return differs >= M.SETTLE_S, differs
end

local function send(own, players, me, dt)
  local now, newcomer = {}, false
  for pid, p in pairs(players) do
    if pid ~= me.pid and (p.x - me.x) ^ 2 + (p.y - me.y) ^ 2 < M.NEAR_M ^ 2 then
      now[pid] = true
      if not members[pid] then newcomer = true end
    end
  end
  members = now
  if not next(now) then return end
  for gid in pairs(own) do
    local dmg, go = damageOf(gid), nil
    go, since[gid] = M.due(newcomer, dmg, sent[gid], since[gid], dt)
    local veh = go and cars.vehicle(gid)
    if veh then
      veh:queueLuaCommand(DAMAGE_VE)
      sent[gid] = dmg or 0
      stats.sent = stats.sent + 1
    end
  end
end

-- the copies: { base = damage once settled, differs, quiet, stale, witnessed, applied, frames }
local function check(others, dt)
  local cam = camera()
  for gid, sid in pairs(others) do
    local c = copies[gid] or {}
    copies[gid] = c
    if bySid[sid] then
      state[gid], bySid[sid] = bySid[sid], nil
      c.stale, c.witnessed = true, isNear(gid, cam)
    end
    local dmg = damageOf(gid)
    if not dmg or cars.isOff(gid) or c.frames or morphs[gid] then c.base = nil
    elseif (c.quiet or 0) > 0 then c.quiet = c.quiet - dt
    elseif not c.base then c.base, c.differs = dmg, 0
    else
      if dmg < M.STEP and c.base >= M.STEP then state[gid], c.applied = nil, nil end       -- (reset by its owner)
      if math.abs(dmg - c.base) < M.STEP then c.differs = 0
      else
        c.differs = c.differs + dt
        if c.differs >= M.COPY_SETTLE_S then       -- (damage of its own; not twice against one state)
          c.stale = c.applied == nil or c.applied ~= state[gid]
          c.witnessed, c.base = isNear(gid, cam), nil
        end
      end
    end
    local veh = c.stale and cam and not cars.isOff(gid) and cars.vehicle(gid)
    local far = veh and d2(veh:getPosition(), cam)
    if far and far <= M.SYNC_RANGE_M ^ 2 and (far >= M.SYNC_FAR_M ^ 2 or not c.witnessed) then
      local s = state[gid] or NONE
      veh:queueLuaCommand(put(REPAIR_VE, s))
      c.applied, c.stale, c.witnessed, c.base, c.quiet = s, nil, nil, nil, M.COPY_SETTLE_S
      stats.applied = stats.applied + 1
    end
  end
  for gid in pairs(copies) do if not others[gid] then copies[gid], state[gid], morphs[gid] = nil, nil, nil end end
end

-- (from the copy's vehicle Lua)
function M.afterReset(gid)
  local c = copies[tonumber(gid)]
  if c then c.frames, stats.repaired = M.REPAIR_FRAMES, stats.repaired + 1 end
end
function M.startMorph(gid) morphs[tonumber(gid)] = 0 end

-- each frame
function M.frame()
  for gid, k in pairs(morphs) do
    local veh = cars.vehicle(gid)
    k = k + 1
    if veh then veh:queueLuaCommand(string.format('if ticinoMorph then ticinoMorph(%.4f) end', k / M.MORPH_STEPS)) end
    morphs[gid] = veh and k < M.MORPH_STEPS and k or nil
    if not morphs[gid] and copies[gid] then copies[gid].base, copies[gid].quiet = nil, M.COPY_SETTLE_S end
  end
  for gid, c in pairs(copies) do
    if c.frames then
      c.frames = c.frames - 1
      if c.frames <= 0 then
        c.frames = nil
        local veh = cars.vehicle(gid)
        if veh then veh:queueLuaCommand(put(PUT_VE, c.applied or NONE)) end
      end
    end
  end
end

-- every CHECK_S. players: the plugin's list; me: { pid, x, y }
function M.check(others, own, players, me, dt)
  check(others, dt)
  send(own, players, me, dt)
end

function M.start() M.on = true end
function M.stop()
  M.on = false
  bySid, state, copies, morphs, sent, since, members = {}, {}, {}, {}, {}, {}, {}
end

return M
