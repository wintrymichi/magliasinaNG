-- The BeamMP server plugin (beammp/Server/TicinoNG/main.lua) under Lua 5.3 with BeamMP's server API stubbed
local events, out, timers = {}, {}, {}
MP = { RegisterEvent = function(e, f) events[e] = f end, CreateEventTimer = function(e, ms) timers[e] = ms end,
  TriggerClientEvent = function(pid, e, d) out[#out + 1] = { pid, e, d } end, GetPlayerName = function(p) return 'p' .. p end }
Util = { JsonEncode = function(t) return t end, JsonDecode = function(s) if s == 'bad' then error('json') end return s_[s] end }
s_ = {}
print = function() end
local G = dofile('beammp/Server/TicinoNG/main.lua')
local function take() local o = out; out = {} return o end
local function pose(pid, t) s_['x' .. pid] = t; _G[events.ticinoPose](pid, 'x' .. pid) end
assert(timers.TICINO_tick == 2000)
pose(1, { v = 1, x = 0, y = 0, z = 300, h = 10, joined = true })
local o = take()
assert(#o == 1 and o[1][1] == -1 and o[1][2] == 'ticinoPlayers' and o[1][3].p['1'].name == 'p1')
pose(2, { v = 1, x = 9000, y = 0, z = 300, joined = true })
o = take()
assert(#o == 2 and o[2][1] == 2 and o[2][2] == 'ticinoGoTo' and o[2][3].x == 0)
pose(2, { v = 1, x = 9000, y = 0, z = 300, joined = true })
assert(#take() == 0, 'only at the first pose')
pose(3, { v = 1, x = 500, y = 0, z = 300, joined = true })
assert(#take() == 1, 'already near')
-- what a client must not get through
for _, b in ipairs({ { v = 2, x = 0, y = 0, z = 0 }, { v = 1, x = 0 / 0, y = 0, z = 0 }, { v = 1, x = 1e9, y = 0, z = 0 }, { v = 1, y = 0, z = 0 }, 5 }) do pose(7, b) end
_G[events.ticinoPose](7, 'bad')
_G[events.ticinoPose](7, string.rep('x', 600))
_G[events.ticinoPose](7, nil)
assert(G.players[7] == nil and #take() == 0)
-- gone, or silent for a while
_G[events.onPlayerDisconnect](1)
_G[events.TICINO_tick]()
o = take()
assert(#o == 1 and o[1][3].p['1'] == nil and o[1][3].p['2'] and o[1][3].t == 2)
for _ = 1, 8 do _G[events.TICINO_tick]() end
take()
assert(next(G.live()) == nil)
-- the time of day
assert(G.time(0, {}) == nil)
G.TIME = 'real'
assert(G.time(0, { hour = 6, min = 30, sec = 0 }).hours == 6.5)
G.TIME, G.TIME_SPEED = '23:00', 60
assert(math.abs(G.time(G.started + 120, {}).hours - 1) < 1e-9)
G.TIME = '25:00'
assert(G.time(0, {}) == nil)
G.TIME = '20:30'
pose(4, { v = 1, x = 0, y = 0, z = 0 })
o = take()
assert(o[2][2] == 'ticinoTime' and o[2][1] == 4 and o[2][3].hours >= 20.5)
