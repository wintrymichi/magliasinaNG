-- Ticino NG on a BeamMP server (Resources/Server/TicinoNG/main.lua; BeamMP's server Lua, 5.3). How to install it and what
-- the server needs besides: beamng/ticino/beammp/README.md.
--
-- BeamMP brings the cars. This tells every player where the others are, on a map 100 km long:
--   ticinoPlayers { t, p = { player id -> { x, y, z, h, name } } }   to everyone each TICK_MS; t: the traffic lights' clock
--   ticinoGoTo { x, y, z, h }                                        to one who joins far from the others: go there
--   ticinoTime { hours, speed }                                      to everyone each TIME_EVERY_S, only when TIME is set
-- from the clients' ticinoPose { v, x, y, z, h, joined } (mod: lua/ge/extensions/ticino/mp.lua).
-- After BeamNG.Earth's server plugin (beammp/Server/BeamNGEarth/main.lua, (c) 2026 TecnaGamer, MIT licence: the text is
-- in beamng/ticino/mod/THIRD_PARTY.md), without its anchors, world building, weather and server list.
local G = {}

-- ===== Settings: change them here, then restart the server =========================================================
G.GO_TO_OTHERS = true       -- a player who joins farther than MEET_M from the others is taken to them
G.MEET_M = 3000
G.TIME = 'off'              -- the time of day for everyone: 'off' (each player's own), 'real' (the server's clock) or 'HH:MM'
G.TIME_SPEED = 1            -- with 'HH:MM': 1 runs as real time, 60 an hour in a minute, 0 stands still
-- ===================================================================================================================

G.PROTO = 1
G.TICK_MS = 2000
G.TIME_EVERY_S = 30
G.STALE_S = 15              -- a player not heard from for this long is not on the map
G.MAX_POSE = 512            -- bytes of a pose
G.LIMIT_M = 200000          -- a place farther than this from the origin is none

G.players = {}              -- player id -> { name, x, y, z, h, t, joinedAt }
G.clock = 0
G.timeIn = 0
G.started = os.time()

local function num(v, lim)
  v = tonumber(v)
  return v and v == v and v >= -lim and v <= lim and v or nil
end

function G.live()
  local out = {}
  for pid, p in pairs(G.players) do if G.clock - p.t <= G.STALE_S then out[pid] = p end end
  return out
end

function G.list()
  local out = { t = G.clock, p = {} }
  for pid, p in pairs(G.live()) do out.p[tostring(pid)] = { x = p.x, y = p.y, z = p.z, h = p.h, name = p.name } end
  return out
end

-- the player longest here but pid
function G.host(pid)
  local best
  for id, p in pairs(G.live()) do
    local b = best and G.players[best]
    if id ~= pid and (not b or p.joinedAt < b.joinedAt or (p.joinedAt == b.joinedAt and id < best)) then best = id end
  end
  return best and G.players[best] or nil
end

-- A pose; returns where this player should go (or nil), and whether they are new
function G.onPose(pid, d, name)
  if type(d) ~= 'table' or tonumber(d.v) ~= G.PROTO then return nil, false end
  local x, y, z = num(d.x, G.LIMIT_M), num(d.y, G.LIMIT_M), num(d.z, 10000)
  if not (x and y and z) then return nil, false end
  local p, h = G.players[pid], num(d.h, 360)
  local new = p == nil
  p = p or { joinedAt = G.clock }
  G.players[pid] = p
  p.name, p.x, p.y, p.z, p.h, p.t = tostring(name or ('player ' .. tostring(pid))), x, y, z, h, G.clock
  if not (new and d.joined == true and G.GO_TO_OTHERS) then return nil, new end
  local o = G.host(pid)
  if o and (o.x - x) ^ 2 + (o.y - y) ^ 2 > G.MEET_M ^ 2 then return { x = o.x, y = o.y, z = o.z, h = o.h }, new end
  return nil, new
end

function G.onLeave(pid) G.players[pid] = nil end

-- The time of day now (nil: each player's own). now: os.time(); date: os.date('*t')
function G.time(now, date)
  local t = tostring(G.TIME or 'off'):lower()
  if t == 'real' then return { hours = date.hour + date.min / 60 + date.sec / 3600, speed = 1 } end
  local h, m = t:match('^(%d%d?):(%d%d)$')
  h, m = tonumber(h), tonumber(m)
  if not h or h > 23 or m > 59 then return nil end
  local speed = math.max(0, math.min(1000, tonumber(G.TIME_SPEED) or 0))
  return { hours = (h + m / 60 + (now - G.started) * speed / 3600) % 24, speed = speed }
end

-- every TICK_MS; returns whether the time is due
function G.tick(s)
  G.clock = G.clock + s
  G.timeIn = G.timeIn - s
  if G.timeIn > 0 then return false end
  G.timeIn = G.TIME_EVERY_S
  return true
end

-- ---------------------------------------------------------------- BeamMP (not there in the tests)
if MP and MP.RegisterEvent then
  local function send(pid, event, t) MP.TriggerClientEvent(pid, event, Util.JsonEncode(t)) end

  function TICINO_onPose(pid, data)
    if type(data) ~= 'string' or #data > G.MAX_POSE then return end
    local ok, d = pcall(Util.JsonDecode, data)
    if not ok then return end
    local place, new = G.onPose(pid, d, MP.GetPlayerName(pid))
    if not new then return end
    send(-1, 'ticinoPlayers', G.list())
    local t = G.time(os.time(), os.date('*t'))
    if t then send(pid, 'ticinoTime', t) end
    if place then send(pid, 'ticinoGoTo', place) end
    print('[TicinoNG] ' .. G.players[pid].name .. ' is on the map' .. (place and ', taken to the others' or ''))
  end

  function TICINO_onLeave(pid) G.onLeave(pid) end

  function TICINO_tick()
    local due = G.tick(G.TICK_MS / 1000)
    if next(G.players) == nil then return end
    send(-1, 'ticinoPlayers', G.list())
    local t = due and G.time(os.time(), os.date('*t'))
    if t then send(-1, 'ticinoTime', t) end
  end

  MP.RegisterEvent('ticinoPose', 'TICINO_onPose')
  MP.RegisterEvent('onPlayerDisconnect', 'TICINO_onLeave')
  MP.RegisterEvent('TICINO_tick', 'TICINO_tick')
  MP.CreateEventTimer('TICINO_tick', G.TICK_MS)
  print('[TicinoNG] plugin loaded (time ' .. tostring(G.TIME) .. ')')
  if tostring(G.TIME):lower() ~= 'off' and not G.time(os.time(), os.date('*t')) then
    print('[TicinoNG] TIME "' .. tostring(G.TIME) .. '" is not off, real or HH:MM: each player has their own')
  end
end

return G
