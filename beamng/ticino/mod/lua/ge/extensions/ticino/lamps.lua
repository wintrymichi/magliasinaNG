-- The street lamps' lights of the streamed level at night (stream.lua calls update()). The zones carry them as the
-- Malcantone does: SpotLights with nightLight "1" and isEnabled false. The game's core/environment/nightLights lists such
-- lights ONCE, when the level starts, and switches that list at dusk and dawn: in the Ticino level nothing is streamed yet
-- then (every log: "Registered 0 night lights"; the Malcantone 2,182), so no lamp was ever lit. Here the live ones
-- (objects.nightLights) are switched, only the MAX nearest within RADIUS_M of the camera; none casts a shadow.
--
-- The same goes for the lit windows and signs (nightEmissive: "Registered 0 night emissive TSStatics"): the game gives
-- them their nightEmissiveColor as instance colour at dusk and black at dawn. objects.lua makes a shape with the colour
-- of now; at dusk and dawn the live ones are changed here, WINDOWS_PER_ROUND a round.
--
-- Settings (/settings/ticino.json): "nightLamps": false leaves them off.   Console: require('ticino/lamps').stats()

local M = {}
local pace = require('ticino/pace')      -- pace.busy: this frame changed the scene already (set by stream.lua)

M.ON = true
M.RADIUS_M = 600           -- the lights are in the scene for 2 tiles (at least 768 m)
M.HYST_M = 40              -- a lit one goes off only this far beyond
M.MAX = 200                -- lit at once at most (Bellinzona has up to 260 within 600 m)
M.EVERY_S = 0.5
M.PER_ROUND = 60           -- switched in one round at most, the nearest first
M.WINDOWS_PER_ROUND = 40
M.PER_FRAME = 0            -- more than 0: a round's lights are switched this many a frame, the nearest first, instead
                           -- of all (up to PER_ROUND) in one frame; the next round waits for the last of them. The same
                           -- lights end up lit
M.SKIP_BUSY = false        -- true, with PER_FRAME: none in a frame in which the streamer changed the scene (pace.busy)
M.DUSK, M.DAWN = 0.25, 0.75 -- time of day (0 noon, 0.5 midnight) when the game does not tell the sun's own (below)

local lit, nLit, live, since = {}, 0, 0, math.huge
local queue, qi = {}, 1       -- PER_FRAME: { id, on } still to switch, from qi on
local stale = {}             -- id -> true: live windows that still have the colour of before dusk or dawn

function M.isNight()
  local env = rawget(_G, 'core_environment')
  local tod = env and env.getTimeOfDay and env.getTimeOfDay()
  local t = type(tod) == 'table' and tod.time
  if type(t) ~= 'number' then return false end
  -- core/environment.lua's rule (0.41): sunset and sunrise of the level's latitude and date, else 0.25 / 0.75
  local dusk, dawn = M.DUSK, M.DAWN
  local sun = rawget(_G, 'core_solarTimeOfDay')
  if sun and sun.getSolarNightWindow then
    local ok, a, b = pcall(sun.getSolarNightWindow, tod)
    if ok and type(a) == 'number' and type(b) == 'number' then dusk, dawn = a, b end
  end
  if dusk > dawn then return t > dusk or t < dawn end
  return t >= dusk and t < dawn
end

local function switch(id, on)
  local o = scenetree.findObjectById(id)
  if not o then return end
  if not pcall(function() o:setLightEnabled(on) end) then o:setField('isEnabled', 0, on and '1' or '0') end
end

function M.reset()
  queue, qi = {}, 1
  lit, nLit, live, since, stale = {}, 0, 0, math.huge, {}
end

-- now, or in the next frames (PER_FRAME)
local function order(id, on)
  if M.PER_FRAME > 0 then queue[#queue + 1] = { id, on } else switch(id, on) end
end

-- objects: its nightWindows (id -> night colour) and night flag
local function windows(objects, night)
  if night ~= objects.night then
    -- everything alive has the other colour from now on
    stale = {}
    for id in pairs(objects.nightWindows) do stale[id] = true end
    objects.night = night
  end
  local n = 0
  for id in pairs(stale) do
    local c = objects.nightWindows[id]
    stale[id] = nil
    local o = c and scenetree.findObjectById(id)
    if o then
      o:setField('instanceColor', 0, night and c or '0 0 0 1')
      pcall(function() o:updateInstanceRenderData() end)     -- (as core/environment.lua does)
      n = n + 1
      if n >= M.WINDOWS_PER_ROUND then return end
    end
  end
end

-- lights: id -> { x, y } of the live ones; (x, y): the camera or the car
function M.update(dt, lights, x, y, objects)
  since = since + (dt or 0)
  if queue[qi] then
    if M.SKIP_BUSY and pace.busy then return end
    for _ = 1, math.max(1, M.PER_FRAME) do
      local q = queue[qi]
      if not q then break end
      qi = qi + 1
      switch(q[1], q[2])
    end
    if queue[qi] then return end
    queue, qi = {}, 1
  end
  if since < M.EVERY_S then return end
  since = 0
  if objects then windows(objects, M.ON and M.isNight()) end
  for id in pairs(lit) do                       -- deleted by the streamer
    if not lights[id] then lit[id] = nil; nLit = nLit - 1 end
  end
  local near = {}
  live = 0
  local night = M.ON and M.isNight()
  if night or nLit > 0 then
    for id, p in pairs(lights) do
      live = live + 1
      local d = math.sqrt((p[1] - x) ^ 2 + (p[2] - y) ^ 2) - (lit[id] and M.HYST_M or 0)
      if night and d <= M.RADIUS_M then near[#near + 1] = { d, id } end
    end
  end
  table.sort(near, function(a, b) if a[1] ~= b[1] then return a[1] < b[1] end return a[2] < b[2] end)
  local want = {}
  for i = 1, math.min(#near, M.MAX) do want[near[i][2]] = true end
  local budget = M.PER_ROUND
  for id in pairs(lit) do
    if budget <= 0 then return end
    if not want[id] then order(id, false); lit[id] = nil; nLit = nLit - 1; budget = budget - 1 end
  end
  for i = 1, math.min(#near, M.MAX) do
    if budget <= 0 then return end
    local id = near[i][2]
    if not lit[id] then order(id, true); lit[id] = true; nLit = nLit + 1; budget = budget - 1 end
  end
end

function M.stats()
  local s = { night = M.isNight(), live = live, lit = nLit }
  if rawget(_G, 'dump') then dump(s) end
  return s
end

return M
