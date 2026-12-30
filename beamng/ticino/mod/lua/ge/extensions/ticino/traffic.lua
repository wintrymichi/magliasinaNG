-- The game's traffic on the streamed Ticino (GE extension 'ticino_traffic', modScript.lua).
--
-- The map of the roads of all Ticino took 27 s and 1.1 GB of Lua, so the level had none and no car drove there. As
-- BeamNG.Earth does (navgraph.lua, (c) 2026 TecnaGamer, MIT licence, THIRD_PARTY.md), the game gets only the roads on the
-- ground there is: ai/cells/<x>_<y>.json (traffic_cells.py, 1 km squares) cut to the terrain's window and handed over
-- with map.reset(nodes), again when the window has moved. The pitfalls of that call are Earth's findings: the vehicles are
-- told (mapmgr.requestMap), the table of nodes stays the same one (the traffic keeps it), the big map is not told, a
-- map.reset by someone else (stream.lua empties the map at the start) is followed by ours.
--   - The next window's nodes are made while the window itself is (stream.lua), PREP_MS a frame; the hand-over waits for a
--     calm frame. While there is no traffic the map is made at the start, at a jump and with the car standing still.
--   - The player's choice of traffic at the level's start is kept until the first map is in: the game would look for roads
--     before.
--   - Bridges and tunnels only have collision near the player's car: the points where the road leaves the terrain are
--     looked for (floors), a car that would drive onto one without collision is put back elsewhere, and those near the
--     player are made with its own cells (objects.extraCols).
-- What the cars themselves do is in magliaso/traffico.lua, the same for the Malcantone.
--
-- Console:  dump(ticino_traffic.status())       settings/ticino.json "traffic": false: as before, no road map
local M = {}

local pace = require('ticino/pace')

M.LEVEL = 'ticino'
M.DIR = '/levels/ticino/ai/cells/'
M.ON = true
M.EDGE_M = 60             -- roads end this far inside the ground
M.PREP_MS = 2
M.PREP_ITEMS = 128        -- between two looks at the clock
M.CACHE = 24              -- squares kept read
M.STILL_S = 3             -- without traffic: a new map only when the car has stood this long
M.WAIT_S = 1.5            -- with traffic: at most this long for a calm frame
M.FLOOR_M = 0.8           -- a road this far from the terrain is on a bridge or in a tunnel
M.FLOOR_STEP_M = 12
M.FLOOR_LOOK_M, M.FLOOR_LOOK_S = 35, 3
M.FLOOR_CELL = 16
M.EXTRA_AHEAD_M = 400     -- floors of the traffic cars this near the player are made with its collision
M.EXTRA_MAX = 24
M.CUT_M, M.CUT_S = 60, 4

local inLevel, index, cache, cacheN = false, nil, {}, 0
local graph = nil         -- { box, cuts, floors } of the map the game has
local prep = nil          -- { box, co, result }
local floorJob = nil
local persistent, ours, foreign = nil, false, false
local held, started, waitSince, stillFor, scatter = nil, false, nil, 0, false
local stats = { maps = 0, nodes = 0, edges = 0 }
local hp = rawget(_G, 'hptimer') and hptimer()

local function clock() return hp and hp:stop() or os.clock() * 1000 end
local function log_(l, m) log(l, 'ticino', 'traffic: ' .. m) end
local function sameBox(a, b) return a and b and a[1] == b[1] and a[2] == b[2] and a[3] == b[3] end
local function inside(b, x, y, m) return x >= b[1] + m and x <= b[3] - m and y >= b[2] + m and y <= b[4] - m end

-- ------------------------------------------------------------------ the squares
local function readJson(path)
  if not FS:fileExists(path) then return nil end
  local ok, t = pcall(jsonDecode, readFile(path) or '')
  return ok and type(t) == 'table' and t or nil
end

local function square(k)
  local c = cache[k]
  if c == nil then
    if cacheN >= M.CACHE then cache, cacheN = {}, 0 end
    c = index.has[k] and readJson(M.DIR .. k .. '.json') or false
    cache[k], cacheN = c, cacheN + 1
    return c, true
  end
  return c
end

-- The game's table of nodes for a box, its cuts { x, y, ux, uy } (roads that go on beyond it) and counts. step(big) is
-- called between pieces of work.
function M.nodesFor(box, step)
  local size, nodes, cuts, nn, ne = index.cell, {}, {}, 0, 0
  local e = M.EDGE_M
  for cy = math.floor((box[2] + e) / size), math.floor((box[4] - e) / size) do
    for cx = math.floor((box[1] + e) / size), math.floor((box[3] - e) / size) do
      local c, read = square(cx .. '_' .. cy)
      if read then step(true) end
      if c then
        local function node(id)
          local n = nodes[id]
          if not n then
            local v = c.n[id]
            n = { pos = vec3(v[1], v[2], v[3]), radius = v[4], links = {} }
            nodes[id], nn = n, nn + 1
          end
          return n
        end
        for _, q in ipairs(c.e) do
          local a, b = c.n[q[1]], c.n[q[2]]
          local ia, ib = inside(box, a[1], a[2], e), inside(box, b[1], b[2], e)
          if ia and ib then
            local A, B = node(q[1]), node(q[2])
            if not A.links[q[2]] then
              local link = { drivability = q[7], oneWay = q[3] == 1, speedLimit = q[6], inNode = q[1], outNode = q[2],
                             lanes = string.rep('-', q[5]) .. string.rep('+', q[4]), inPos = A.pos, outPos = B.pos,
                             inRadius = q[8], outRadius = q[9] }
              A.links[q[2]], B.links[q[1]] = link, link
              ne = ne + 1
            end
          elseif ia ~= ib then
            local p, o = ia and a or b, ia and b or a
            cuts[#cuts + 1] = { p[1], p[2] }
          end
          step()
        end
      end
    end
  end
  return { nodes = nodes, cuts = cuts, nn = nn, ne = ne }
end

local function prepare(box, whole)
  if not prep or not sameBox(prep.box, box) then
    prep = { box = box, co = coroutine.create(function()
      local n = 0
      return M.nodesFor(box, function(big)
        n = n + 1
        if big or n >= M.PREP_ITEMS then n = 0 coroutine.yield() end
      end)
    end) }
  end
  local t0 = clock()
  while not prep.result and (whole or clock() - t0 < M.PREP_MS) do
    local ok, r = coroutine.resume(prep.co)
    if not ok then error(r) end
    if coroutine.status(prep.co) == 'dead' then prep.result = r end
  end
  return prep.result
end

-- ------------------------------------------------------------------ bridges and tunnels
-- the points of the roads that are not on the terrain: { [square of FLOOR_CELL m] = { z, z2, .. } }
local function findFloors(nodes, out)
  local ground, n = core_terrain.getTerrainHeight, 0
  local C = M.FLOOR_CELL
  for id, a in pairs(nodes) do
    for other, l in pairs(a.links) do
      local b = nodes[other]
      if b then
        local d = b.pos - a.pos
        local parts = math.max(1, math.ceil(d:length() / M.FLOOR_STEP_M))
        for k = 0, parts do
          local p = a.pos + d * (k / parts)
          local h = ground(p)
          if h and math.abs(h - p.z) > M.FLOOR_M then
            -- in every square within half a one: the cars drive beside the line
            for i = math.floor(p.x / C - 0.5), math.floor(p.x / C + 0.5) do
              for j = math.floor(p.y / C - 0.5), math.floor(p.y / C + 0.5) do
                local key = i * 65536 + j
                local t = out[key]
                if not t then t = {} out[key] = t end
                if math.abs((t[#t] or -1e9) - p.z) > 1 then t[#t + 1] = p.z end
              end
            end
          end
        end
        n = n + parts
        if n > M.PREP_ITEMS then n = 0 coroutine.yield() end
      end
    end
  end
end

local function floorAt(x, y, z)
  local t = graph and graph.floors[math.floor(x / M.FLOOR_CELL) * 65536 + math.floor(y / M.FLOOR_CELL)]
  for _, q in ipairs(t or {}) do if math.abs(q - z) < 4 then return true end end
  return false
end

local objects
-- the first point without collision of a bridge or tunnel a car drives to; every such point goes to fn
local function lookAhead(x, y, z, dx, dy, reach, fn)
  objects = objects or require('ticino/objects')
  for s = 0, reach, M.FLOOR_CELL * 0.75 do
    local px, py = x + dx * s, y + dy * s
    if floorAt(px, py, z) and not objects.colSolid(px, py) then
      if not fn then return true end
      fn(px, py)
    end
  end
  return false
end

local world = {
  inside = function(x, y, m) return graph == nil or inside(graph.now or graph.box, x, y, m) end,
  toCut = function(x, y, dx, dy, v)
    local r = math.max(M.CUT_M, v * M.CUT_S, v * v / 5 + 30)
    for _, c in ipairs(graph and graph.cuts or {}) do
      local vx, vy = c[1] - x, c[2] - y
      local d = math.sqrt(vx * vx + vy * vy)
      if d <= r and vx * dx + vy * dy >= 0.7071 * d then return true end
    end
    return false
  end,
  noFloor = function(x, y, z, dx, dy, v)
    return graph ~= nil and lookAhead(x, y, z, dx, dy, math.max(M.FLOOR_LOOK_M, v * M.FLOOR_LOOK_S))
  end,
}
M._world = world

-- objects.lua: the points of bridges and tunnels to make with the player's own collision cells
local function extraCols()
  local gt = rawget(_G, 'gameplay_traffic')
  if not graph or not gt or gt.getState() ~= 'on' then return {} end
  local pv, out = getObjectByID(be:getPlayerVehicleID(0)), {}
  local pp = pv and pv:getPosition()
  for id in pairs(gt.getTrafficData() or {}) do
    local o = getObjectByID(id)
    if pp and o and o ~= pv and o:getActive() and #out < M.EXTRA_MAX then
      local p, f = o:getPosition(), o:getDirectionVector()
      if (p - pp):length() < M.EXTRA_AHEAD_M then
        lookAhead(p.x, p.y, p.z, f.x, f.y, 160, function(x, y) if #out < M.EXTRA_MAX then out[#out + 1] = { x, y } end end)
      end
    end
  end
  return out
end

-- ------------------------------------------------------------------ the map to the game
local function handOver(r, box)
  local t0 = clock()
  if rawget(_G, 'ticino_lights') then pcall(ticino_lights.beforeMapReset) end
  local trig = guihooks.trigger
  guihooks.trigger = function(name, ...) if name ~= 'NavigationMapChanged' then return trig(name, ...) end end
  ours = true
  local ok, err = pcall(map.reset, r.nodes)
  ours = false
  guihooks.trigger = trig
  if not ok then error(err) end
  local m = map.getMap()
  if persistent and persistent ~= m.nodes then
    table.clear(persistent)
    for k, v in pairs(m.nodes) do persistent[k] = v end
    m.nodes = persistent
  else
    persistent = m.nodes
  end
  be:queueAllObjectLua('mapmgr.requestMap()')
  graph = { box = box, cuts = r.cuts, floors = {} }
  local g, nodes = graph, persistent
  floorJob = coroutine.create(function() findFloors(nodes, g.floors) end)
  prep, foreign, waitSince = nil, false, nil
  stats.maps, stats.nodes, stats.edges, stats.cuts, stats.ms = stats.maps + 1, r.nn, r.ne, #r.cuts, clock() - t0
end

local function stepFloors(whole)
  local t0 = clock()
  while floorJob and (whole or clock() - t0 < M.PREP_MS) do
    local ok, err = coroutine.resume(floorJob)
    if not ok then log_('W', 'floors: ' .. tostring(err)) end
    if not ok or coroutine.status(floorJob) == 'dead' then floorJob = nil end
  end
end

-- ------------------------------------------------------------------ the player's choice at the level's start
-- freeroam starts the traffic when the camera is ready, on a map without roads: its options wait here for the first map
function M.hold(o)
  if type(o) ~= 'table' or held or started or o.trafficMode ~= 'enabled' then return end
  held = { o = o, mode = o.trafficMode, parked = o.trafficParked, amount = tonumber(o.trafficAmount) or -1,
           police = o.trafficPolice == 'enabled' }
  o.trafficMode = 'disabled'
  -- (the game leaves the parked cars out when both are chosen and its own setting says so; alone it would spawn them)
  if o.trafficParked == 'enabled' and settings and settings.getValue('trafficParkedVehicles') == false then
    o.trafficParked = 'disabled'
  end
end

local function giveBack()
  if held then held.o.trafficMode, held.o.trafficParked = held.mode, held.parked end
end

local function start()
  started = true
  if not held then return end
  giveBack()
  local h = held
  held = nil
  if not gameplay_traffic and extensions then extensions.load('gameplay_traffic') end
  if gameplay_traffic and gameplay_traffic.getState() ~= 'on' then
    log_('I', string.format('started with the first road map (%s cars%s)', h.amount < 0 and 'the game\'s number of' or h.amount,
      h.police and ', police' or ''))
    gameplay_traffic.setupTraffic(h.amount, { police = h.police })
  end
end

local function freeroamOptions()
  local f = rawget(_G, 'freeroam_freeroam')
  return f and f.spawningOptionsHelper
end

local function wanted()
  local gt = rawget(_G, 'gameplay_traffic')
  return held ~= nil or (gt and gt.getState and gt.getState() ~= 'off') or false
end

-- ------------------------------------------------------------------ every frame
local function step(dtSim)
  local now, coming, jump = ticino_stream.ground()
  if not now then return end
  if graph then
    if graph.now and not sameBox(graph.now, now) or not graph.now and not sameBox(graph.box, now) then
      graph.now = now               -- (the ground has moved: the cars left without it are put back at once)
      if rawget(_G, 'magliaso_traffico') then magliaso_traffico.lookNow() end
    end
  end
  if jump then scatter = true end
  local have = graph and sameBox(graph.box, now) and not foreign
  if have then
    stepFloors(jump)
    if not started and not jump then start() end
    if scatter and not jump and not floorJob then
      scatter = false
      if rawget(_G, 'magliaso_traffico') then magliaso_traffico.scatter() end
    end
    if coming and wanted() then prepare(coming) end
    return
  end
  local need = not graph or foreign or jump or wanted()
  if not need then
    local v = getObjectByID(be:getPlayerVehicleID(0))
    stillFor = v and v:getVelocity():length() < 0.5 and stillFor + dtSim or 0
    if stillFor < M.STILL_S then return end
  end
  local r = prepare(now, jump)
  if not r then return end
  if jump then handOver(r, now) return end
  waitSince = waitSince or clock()
  local function go() handOver(r, now) end
  if clock() - waitSince > M.WAIT_S * 1000 and not pace.busy then go() else ticino_stream.inCalmFrame(go) end
end

local function off(why)
  M.broken = why
  log_('E', 'off: ' .. why)
  giveBack()
  held = nil
end

function M.onUpdate(_, dtSim)
  if not inLevel or not index or M.broken or not rawget(_G, 'ticino_stream') then return end
  local ok, err = pcall(step, dtSim or 0)
  if not ok then off(tostring(err)) end
end

function M.onNavgraphReloaded() if inLevel and not ours then foreign = true end end

local function reset()
  giveBack()
  if rawget(_G, 'magliaso_traffico') then magliaso_traffico.world = nil end
  if objects or package.loaded['ticino/objects'] then require('ticino/objects').extraCols = nil end
  inLevel, index, cache, cacheN, graph, prep, floorJob = false, nil, {}, 0, nil, nil, nil
  persistent, foreign, held, started, waitSince, stillFor, scatter = nil, false, nil, false, nil, 0, false
  M.broken = nil
  stats = { maps = 0, nodes = 0, edges = 0 }
end

-- is the level ours and its traffic to be made? (index of the squares read)
local function enter(path)
  if inLevel then return true end
  if type(path) ~= 'string' or not path:find('/levels/' .. M.LEVEL .. '/', 1, true) then return false end
  local s = readJson('/settings/ticino.json') or {}
  if not M.ON or s.traffic == false or s.aiMap == true then return false end
  local d = readJson(M.DIR .. 'index.json')
  if not d or type(d.cells) ~= 'table' then
    log_('W', 'no ' .. M.DIR .. 'index.json in this base: no road map')
    return false
  end
  d.has = {}
  for _, k in ipairs(d.cells) do d.has[k] = true end
  index, inLevel = d, true
  return true
end

function M.onClientPreStartMission(path)
  reset()
  if enter(path) then M.hold(freeroamOptions()) end
end

function M.onClientPostStartMission(path)
  if not enter(path) then return end
  M.hold(freeroamOptions())
  if rawget(_G, 'magliaso_traffico') then magliaso_traffico.world = world end
  require('ticino/objects').extraCols = extraCols
end

M.onClientEndMission = reset
M.onExtensionUnloaded = reset

function M.status()
  local s = { inLevel = inLevel, broken = M.broken, waiting = held ~= nil, started = started, box = graph and graph.box,
              wanted = inLevel and wanted() }
  for k, v in pairs(stats) do s[k] = v end
  local n = 0
  for _ in pairs(graph and graph.floors or {}) do n = n + 1 end
  s.floorSquares = n
  return s
end

return M
