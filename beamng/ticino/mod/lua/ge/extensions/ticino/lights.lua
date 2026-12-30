-- The traffic lights of the Ticino (GE extension 'ticino_lights', modScript.lua). beamng/pipeline/traffic_lights.py puts
-- them into every zone as the game wants them (signals.json, heads with a signalInstance); region_net.py takes them out
-- of the zones for the streamed level, because the game's own system (core/trafficSignals.lua)
--   - needs an AI map: without one (settings "aiMap" false, the default) no instance finds its road, each logs an error
--     (8,040 lines) and no lamp is ever switched;
--   - looks for the heads once, at the start, among all the TSStatics of the scene: streamed ones are not there yet.
-- So here:
--   lights.json      the heads are made round the camera (RADIUS_M, dropped beyond it + HYST_M) and their lamps switched
--                    from the junction's program: the state is a function of this extension's clock (simulation time,
--                    so it stops with the pause), a head made later shows what its junction shows.
--                    The hand-made lights (pipeline/cadenazzo.py) are part of the houses' shapes and dark: of them only the
--                    lenses are here, one object each, hidden while the lamp is off.
--   ai/signals.json  only with an AI map: the signals within AI_RADIUS_M of the camera go to core_trafficSignals, which
--                    makes the AI cars stop, at the same point of the cycle as the lamps; again after AI_MOVE_M and after
--                    every new AI map. An instance without a road of its own is left out, so nothing is logged.
--
-- Console:  ticino_lights.stats()   ticino_lights.near(5)   ticino_lights.register()

local base = require('ticino/base')       -- index() and plan(): the grid and the ring of base.lua's sounds
local pace = require('ticino/pace')      -- pace.busy: this frame changed the scene already (set by stream.lua)

local M = {}

M.LEVEL = 'ticino'
M.FILE = '/levels/ticino/lights.json'
M.AI_FILE = '/levels/ticino/ai/signals.json'
M.LIGHTS = true            -- settings "trafficLights": false makes none
M.RADIUS_M = 600
M.HYST_M = 150
M.MOVE_M = 50
M.CELL_M = 500
M.PER_FRAME = 1            -- heads made or dropped a frame at most
M.SKIP_BUSY = true         -- true: no head is made or dropped in a frame in which the streamer changed the scene (at
                           -- most 18 heads come with one MOVE_M, and they come 600 m away: some frames later is not
                           -- seen). The lamps are never held back: all the heads switch in the same frame.
M.TICK_S = 0.1             -- the lamps are looked at this often
M.AI_RADIUS_M = 1500
M.AI_MOVE_M = 500
M.ROAD_M = 6               -- an instance further than this from its nearest AI road has none
M.GROUP = 'ticino_traffic_lights'

local KEYS = { 'instanceColor', 'instanceColor1', 'instanceColor2' }     -- red, yellow, green
local OFF, ON = '0 0 0 1', '1 1 1 1'

local inLevel = false
local L = nil              -- lights.json + grid
local sig = nil            -- ai/signals.json, read when an AI map is there
local live = {}            -- head index -> { id, lamps shown }
local liveCount = 0
local clock = 0
local tick = 0
local lastXY, lastAI, queue = nil, nil, nil
local ai = { instances = 0, noRoad = 0, rounds = 0 }

local function log_(level, msg) if rawget(_G, 'log') then log(level, 'ticino', msg) else print(msg) end end

-- ------------------------------------------------------------------ pure parts (tests/lights_test.lua)
-- the lamps (1 red + 2 yellow + 4 green) of a program at time t: before its phase and after it the last step's
function M.lamps(p, t)
  local u = (t - p.start) % p.cycle
  local s = p.steps[#p.steps][2]
  for _, q in ipairs(p.steps) do
    if u < q[1] then break end
    s = q[2]
  end
  return s
end

-- the part of the signals within r m of (x, y), as plain tables: whole junctions (a sequence with all its instances),
-- signs one by one. roadOf(instance) -> true when the instance hangs on a road; t: the clock the lamps run by.
function M.window(s, x, y, r, t, roadOf)
  local bySeq, out, r2 = {}, { instances = {}, controllers = {}, sequences = {} }, r * r
  local ctrl, need, noRoad = {}, {}, 0
  for _, c in ipairs(s.controllers) do ctrl[c.id] = c end
  local function near(i) return (i.pos[1] - x) ^ 2 + (i.pos[2] - y) ^ 2 <= r2 end
  for _, i in ipairs(s.instances) do
    local q = i.sequenceId or 0
    if q ~= 0 and not bySeq[q] and near(i) then bySeq[q] = true end
  end
  for _, i in ipairs(s.instances) do
    local q = i.sequenceId or 0
    if (q ~= 0 and bySeq[q]) or (q == 0 and near(i)) then
      if roadOf(i) then
        out.instances[#out.instances + 1] = i
        if not need[i.controllerId] and ctrl[i.controllerId] then need[i.controllerId] = true end
      else
        noRoad = noRoad + 1
      end
    end
  end
  for _, q in ipairs(s.sequences) do
    if bySeq[q.id] then
      local cycle = 0
      for _, ph in ipairs(q.phases) do
        local d = 0
        for _, cid in ipairs(ph.controllerIds) do
          need[cid] = true
          local u = 0
          for _, st in ipairs(ctrl[cid].states) do u = u + st.duration end
          d = math.max(d, u)
        end
        cycle = cycle + d
      end
      -- the game counts from 0 again: start as far in the past as the junction is into its cycle
      out.sequences[#out.sequences + 1] = { id = q.id, name = q.name, phases = q.phases,
                                            startTime = -((t - (q.startTime or 0)) % cycle) }
    end
  end
  for _, c in ipairs(s.controllers) do if need[c.id] then out.controllers[#out.controllers + 1] = c end end
  return out, noRoad
end

-- ------------------------------------------------------------------ the game
local function readJson(path)
  if not FS:fileExists(path) then return nil end
  local ok, t = pcall(jsonDecode, readFile(path) or '')
  if ok and type(t) == 'table' then return t end
  log_('W', path .. ' is not valid JSON: ignored')
end

local function camXY()
  local cam = rawget(_G, 'core_camera')
  if cam and cam.getPositionXYZ then
    local ok, x, y = pcall(cam.getPositionXYZ)
    if ok and type(x) == 'number' then return x, y end
  end
end

local function group()
  local g = scenetree.findObject(M.GROUP)
  if not g then
    g = createObject('SimGroup')
    g.canSave = false
    g:registerObject(M.GROUP)
    scenetree.MissionGroup:addObject(g)
  end
  return g
end

-- lamp: the bit of a single lens (lights.json, tenth value of a head): drawn while its lamp is lit, else hidden
local function show(o, rec, s)
  if rec.s == s then return end
  rec.s = s
  if rec.lamp then
    o:setHidden(s % (2 * rec.lamp) < rec.lamp)
    return
  end
  o:setField(KEYS[1], 0, s % 2 >= 1 and ON or OFF)
  o:setField(KEYS[2], 0, s % 4 >= 2 and ON or OFF)
  o:setField(KEYS[3], 0, s >= 4 and ON or OFF)
end

local function make(i)
  local h = L.heads[i]
  local o = createObject('TSStatic')
  if not o then return end
  if not h[10] then o.useInstanceRenderData = false end    -- as the game's createSignalObject: instanceColor is ours
  o:setField('shapeName', 0, L.shapes[h[9] + 1])
  o:setField('dynamic', 0, 'true')
  o:setField('collisionType', 0, 'None')
  o:setField('decalType', 0, 'None')
  o:setField('annotation', 0, 'TRAFFIC_SIGNALS')
  o.canSave = false
  o:setPosition(vec3(h[1], h[2], h[3]))
  o:registerObject('')
  o:setPosRot(h[1], h[2], h[3], h[4], h[5], h[6], h[7])
  group():addObject(o)
  local rec = { id = o:getID(), lamp = h[10] }
  live[i], liveCount = rec, liveCount + 1
  show(o, rec, M.lamps(L.programs[h[8] + 1], clock))
end

local function drop(i)
  local rec = live[i]
  live[i], liveCount = nil, liveCount - 1
  local o = rec and scenetree.findObjectById(rec.id)
  if o then o:delete() end
end

local function moved(from, x, y, d) return not from or (x - from[1]) ^ 2 + (y - from[2]) ^ 2 > d * d end

local function stepHeads(x, y)
  if moved(lastXY, x, y, M.MOVE_M) then
    lastXY = { x, y }
    queue = base.plan(L.heads, L.grid, M.CELL_M, live, x, y, M.RADIUS_M, M.HYST_M)
    queue.ai, queue.di = 1, 1
  end
  if not queue or (M.SKIP_BUSY and pace.busy) then return end
  local budget = M.PER_FRAME
  while budget > 0 and queue.di <= #queue.drop do
    local i = queue.drop[queue.di]
    queue.di = queue.di + 1
    if live[i] then drop(i); budget = budget - 1 end
  end
  while budget > 0 and queue.ai <= #queue.add do
    local i = queue.add[queue.ai]
    queue.ai = queue.ai + 1
    if not live[i] then make(i); budget = budget - 1 end
  end
  if queue.di > #queue.drop and queue.ai > #queue.add then queue = nil end
end

local function hasMap()
  local m = rawget(_G, 'map')
  local t = m and m.getMap and m.getMap()
  return t and t.nodes and next(t.nodes) ~= nil
end

-- The cars get the new signals with the old entries that are not in them: an AI car remembers the junction it drives to and
-- reads its signals without a look whether they are there (ai.lua; BeamNG.Earth's navgraph.lua: every car near a junction
-- that had left the map stopped with "attempt to index a nil value").
function M.setSignalsLua(data)
  return 'do local old, new = mapmgr.signalsData, ' .. data .. '\n'
    .. 'if old and new then for a, t in pairs(old) do local n = new[a] if not n then new[a] = t else '
    .. 'for b, u in pairs(t) do if n[b] == nil then n[b] = u end end end end end\n'
    .. 'mapmgr.setSignals(new) end'
end

-- the signals round the camera into the game's own system. Only when there is an AI map.
function M.register(x, y)
  local ts = rawget(_G, 'core_trafficSignals')
  if not ts or not ts.setupSignals then return false, 'no core_trafficSignals' end
  if not hasMap() then return false, 'no AI map' end
  if not x then x, y = camXY() end
  if not x then return false, 'no camera' end
  sig = sig or readJson(M.AI_FILE)
  if not sig then return false, 'no ' .. M.AI_FILE end
  local w, noRoad = M.window(sig, x, y, M.AI_RADIUS_M, clock, function(i)
    local n1, _, d = map.findClosestRoad(vec3(i.pos[1], i.pos[2], i.pos[3]))
    return n1 and d <= M.ROAD_M
  end)
  local data = { instances = {}, controllers = {}, sequences = {} }
  for k, i in ipairs(w.instances) do
    data.instances[k] = ts.newSignal({ id = i.id, name = i.name, group = i.group, controllerId = i.controllerId,
      sequenceId = i.sequenceId, startDisabled = i.startDisabled,
      pos = vec3(i.pos[1], i.pos[2], i.pos[3]), dir = vec3(i.dir[1], i.dir[2], i.dir[3]) })
  end
  for k, c in ipairs(w.controllers) do
    local st = {}
    for n, q in ipairs(c.states) do st[n] = { state = q.state, duration = q.duration } end
    data.controllers[k] = ts.newController({ id = c.id, name = c.name, type = c.type, isSimple = c.isSimple,
      defaultIndex = c.defaultIndex, states = st })
  end
  for k, q in ipairs(w.sequences) do
    local ph = {}
    for n, p in ipairs(q.phases) do ph[n] = { controllerIds = p.controllerIds } end
    data.sequences[k] = ts.newSequence({ id = q.id, name = q.name, startTime = q.startTime, phases = ph })
  end
  -- the heads are ours: without this the game walks every TSStatic of the scene once per instance to find none
  local real = getObjectsByClass
  getObjectsByClass = function(c) if c == 'TSStatic' then return {} end return real(c) end
  local ok, err = pcall(function()
    if data.instances[1] then ts.setupSignals(data, false, true) else ts.resetSignals() end
  end)
  getObjectsByClass = real
  if not ok then return false, tostring(err) end
  -- the cars on the road have the old list; updates of it still in the mailbox would hit the new one
  be:sendToMailbox('trafficSignalUpdates', lpack.encodeBin({}))
  be:queueAllObjectLua(M.setSignalsLua(serialize(ts.getMapNodeSignals())))
  ai.instances, ai.noRoad, ai.rounds = #data.instances, noRoad, ai.rounds + 1
  return true
end

function M.stats()
  local s = { inLevel = inLevel, clock = clock, heads = L and #L.heads or 0, live = liveCount, aiInstances = ai.instances,
              aiNoRoad = ai.noRoad, aiRounds = ai.rounds, aiError = ai.err }
  if rawget(_G, 'dump') then dump(s) end
  return s
end

-- the n nearest live heads: { distance, place, lamps }
function M.near(n)
  local x, y = camXY()
  local out = {}
  for i, rec in pairs(live) do
    local h = L.heads[i]
    out[#out + 1] = { d = math.floor(math.sqrt((h[1] - x) ^ 2 + (h[2] - y) ^ 2) + 0.5), pos = { h[1], h[2], h[3] },
      lamps = ({ [0] = 'dark', 'red', 'yellow', 'red+yellow', 'green' })[rec.s] or rec.s, controller = h[8] }
  end
  table.sort(out, function(a, b) return a.d < b.d end)
  for k = #out, (n or 5) + 1, -1 do out[k] = nil end
  if rawget(_G, 'dump') then dump(out) end
  return out
end

-- BeamMP (ticino_mp): the same clock for every player, corrected when it is more than tol seconds off
function M.setClock(t, tol)
  if not inLevel or math.abs(clock - t) <= (tol or 0) then return false end
  clock, lastAI = t, nil                     -- (the AI's signals start from the clock: given again)
  return true
end

function M.onClientPostStartMission(levelPath)
  inLevel = type(levelPath) == 'string' and levelPath:find('/levels/' .. M.LEVEL .. '/', 1, true) ~= nil
  L, sig, live, liveCount, queue, lastXY, lastAI, clock, tick = nil, nil, {}, 0, nil, nil, nil, 0, 0
  ai = { instances = 0, noRoad = 0, rounds = 0 }
  if not inLevel then return end
  local s = readJson('/settings/ticino.json') or {}
  if s.trafficLights == false or not M.LIGHTS then return end
  local d = readJson(M.FILE)
  if not d or type(d.heads) ~= 'table' or type(d.programs) ~= 'table' then return end
  L = d
  if type(d.radius) == 'number' then M.RADIUS_M = d.radius end
  L.grid = base.index(L.heads, M.CELL_M)
  log_('I', string.format('traffic lights: %d heads, %d programs', #L.heads, #L.programs))
end

function M.onClientEndMission()
  inLevel = false
  L, sig, live, liveCount, queue, lastXY, lastAI = nil, nil, {}, 0, nil, nil, nil
end

-- before stream.lua reads the AI map again: the game would hang its old signals on the new map by itself, walking all
-- the scene's TSStatics once per instance; onNavgraphReloaded gives it the ones round the camera anew
function M.beforeMapReset()
  local ts = rawget(_G, 'core_trafficSignals')
  if inLevel and ai.instances > 0 and ts and ts.resetSignals then
    ts.resetSignals()
    ai.instances = 0
  end
end

-- a new AI map (base.lua's roads, a jump of the streamer): the signals hang on its nodes, give them again
function M.onNavgraphReloaded() lastAI = nil end

function M.onUpdate(_, dtSim)
  if not inLevel or not L then return end
  clock = clock + (dtSim or 0)
  local ok, err = pcall(function()
    local x, y = camXY()
    if not x then return end
    stepHeads(x, y)
    tick = tick + (dtSim or 0)
    if tick >= M.TICK_S then
      tick = 0
      for i, rec in pairs(live) do
        local s = M.lamps(L.programs[L.heads[i][8] + 1], clock)
        if s ~= rec.s then
          local o = scenetree.findObjectById(rec.id)
          if o then show(o, rec, s) end
        end
      end
    end
    if moved(lastAI, x, y, M.AI_MOVE_M) and hasMap() then
      lastAI = { x, y }
      local done, why = M.register(x, y)
      if not done and ai.err ~= why then
        ai.err = why
        log_('W', 'traffic lights not given to the AI: ' .. tostring(why))
      end
    end
  end)
  if not ok then
    log_('E', 'traffic lights stopped: ' .. tostring(err))
    L = nil
  end
end

return M
