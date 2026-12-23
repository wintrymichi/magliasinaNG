-- MagliasinaNG "pari" bench (2026-12-22, test tool, NOT in any mod): the same measure on any level, so that Ticino can be
-- compared with the Malcantone. From the main menu it loads cfg.level at cfg.spawn, waits until the level is ready, lets
-- the AI drive the player's car (mode "ai") or flies the free camera along cfg.points (mode "fly") for cfg.seconds, and
-- records the wall time of EVERY frame itself (no streamer diagnostics needed).
-- Config: /mngpari/cfg.json
--   { "label": "ticino_lugano", "level": "ticino", "spawn": "ti_1_0_spawn_mid", "mode": "ai", "seconds": 600,
--     "settle": 30, "speedMode": "legal", "aggression": 0.4, "speed": 33, "points": [[x, y], ...] }
-- Results: /mngpari/<label>_frames.csv (t_s, ms, x, y, kmh, wall_ms) and /mngpari/<label>_summary.txt; progress in /mngpari/out.txt.
local M = {}

local cfg, phase, t, tTotal = nil, 'menu', 0, 0
local lines, frames, legs, total = {}, {}, nil, 0
local px, py, kmh = 0, 0, 0

local function out(s)
  lines[#lines + 1] = os.date('%H:%M:%S') .. ' ' .. s
  pcall(writeFile, '/mngpari/out.txt', table.concat(lines, '\n') .. '\n')
end

local function ground(x, y)
  local ok, h = pcall(function() return be:getSurfaceHeightBelow(vec3(x, y, 3000)) end)
  if ok and type(h) == 'number' and h > -1000 then return h end
  ok, h = pcall(function() return core_terrain.getTerrainHeight(vec3(x, y, 0)) end)
  if ok and type(h) == 'number' then return h end
  return 300
end

local function pointAt(d)
  for _, l in ipairs(legs) do
    if d <= l.len then
      local f = d / l.len
      return l.a[1] + (l.b[1] - l.a[1]) * f, l.a[2] + (l.b[2] - l.a[2]) * f, l.dx, l.dy
    end
    d = d - l.len
  end
  local l = legs[#legs]
  return l.b[1], l.b[2], l.dx, l.dy
end

local function memMB()
  local ok, r = pcall(function()
    local m = Engine.Platform.getMemoryInfo()
    return m and (m.processPhysUsed or m.processVirtUsed)
  end)
  if ok and type(r) == 'number' then return r / 1048576 end
  return -1
end

local function summary()
  local n = #frames
  if n == 0 then out('no frames'); return end
  local ms, sum = {}, 0
  for i, f in ipairs(frames) do ms[i] = f[2]; sum = sum + f[2] end
  table.sort(ms)
  local function pct(p) return ms[math.max(1, math.min(n, math.floor(n * p + 0.5)))] end
  local c33, c50, c100, c200, slow = 0, 0, 0, 0, 0
  for _, v in ipairs(ms) do
    if v > 33.4 then c33 = c33 + 1 end
    if v > 50 then c50 = c50 + 1; slow = slow + v end
    if v > 100 then c100 = c100 + 1 end
    if v > 200 then c200 = c200 + 1 end
  end
  -- 1% low = mean fps of the slowest 1 % of frames
  local k, s1 = math.max(1, math.floor(n / 100)), 0
  for i = n - k + 1, n do s1 = s1 + ms[i] end
  local s = string.format(
    'label=%s level=%s mode=%s seconds=%.0f frames=%d mean_fps=%.1f median_ms=%.1f p99_ms=%.1f low1_fps=%.1f ' ..
    'worst_ms=%.0f over33=%d over50=%d over100=%d over200=%d time_over50_s=%.1f mem_mb=%.0f',
    cfg.label, cfg.level, cfg.mode, sum / 1000, n, n / (sum / 1000), pct(0.5), pct(0.99), 1000 / (s1 / k),
    ms[n], c33, c50, c100, c200, slow / 1000, memMB())
  out(s)
  pcall(writeFile, '/mngpari/' .. cfg.label .. '_summary.txt', s .. '\n')
  local rows = { 't_s,ms,x,y,kmh,wall_ms' }
  for i, f in ipairs(frames) do rows[i + 1] = string.format('%.3f,%.2f,%.0f,%.0f,%.0f,%.2f', f[1], f[2], f[3], f[4], f[5], f[6] or 0) end
  pcall(writeFile, '/mngpari/' .. cfg.label .. '_frames.csv', table.concat(rows, '\n') .. '\n')
end

-- "random" never starts on these levels (r0): "traffic", asked again while the car stands still
local function aiDrive()
  local veh = getPlayerVehicle(0)
  if veh then
    veh:queueLuaCommand('ai.setMode("traffic"); ai.setSpeedMode("' .. (cfg.speedMode or 'legal') .. '"); ai.setAggression(' .. (cfg.aggression or 0.4) .. ')')
  end
end

local function ready()
  if not getPlayerVehicle(0) and cfg.mode == 'ai' then return false end
  if cfg.level == 'ticino' then
    local s = rawget(_G, 'ticino_stream') and ticino_stream.status and ticino_stream.status()
    return type(s) == 'table' and s.moves and s.moves >= 1
  end
  return scenetree.findObject('theLevelInfo') ~= nil
end

-- dtReal is smoothed by the game and hides every spike: the frame time is dtRaw. But this onUpdate runs after the
-- streamer's in the same frame, so a clock read here falls between the streamer's Lua and the render of that frame: a frame
-- of 32 + 40 ms is two rows. wall_ms in the Ticino is the streamer's own frame (ticino_stream.frameMs, read before its
-- work: one row late); in the Malcantone, or with an older mod, the time from this onUpdate to the last one.
local wallClock, wallLast = nil, nil
local function wallMs()
  if wallClock == nil then
    local ok, h = pcall(function() return hptimer() end)
    wallClock = ok and h or false
    return 0
  end
  local own = wallClock and wallClock:stopAndReset() or 0
  local s = rawget(_G, 'ticino_stream')
  return type(s) == 'table' and s.frameMs or own
end
local function onUpdate(dtReal, dtSim, dtRaw)
  local dt = dtRaw or dtReal or 0
  wallLast = wallMs()
  t = t + dt
  if phase == 'menu' and t > 5 then
    cfg = jsonReadFile('/mngpari/cfg.json')
    -- settings.json alone is not enough (r0, 2026-12-22: capped at 41 fps)
    pcall(function()
      settings.setValue('fpsLimitEnabled', false)
      settings.setValue('fpsLimitBackgroundEnabled', false)
    end)
    if cfg.points then
      legs = {}
      for i = 2, #cfg.points do
        local a, b = cfg.points[i - 1], cfg.points[i]
        local dx, dy = b[1] - a[1], b[2] - a[2]
        local len = math.sqrt(dx * dx + dy * dy)
        legs[#legs + 1] = { a = a, b = b, len = len, dx = dx / len, dy = dy / len }
        total = total + len
      end
    end
    phase, t = 'loading', 0
    local ok, err = pcall(function()
      if freeroam_freeroam.spawningOptionsHelper then freeroam_freeroam.spawningOptionsHelper.trafficMode = 'disabled' end
      return freeroam_freeroam.startFreeroamByName(cfg.level, cfg.spawn)
    end)
    out(string.format('start %s at %s: %s %s', cfg.level, tostring(cfg.spawn), tostring(ok), tostring(err)))
  elseif phase == 'loading' then
    if ready() then
      out(string.format('loaded after %.0f s, mem %.0f MB', t, memMB()))
      phase, t = 'settle', 0
    elseif t > 900 then
      out('TIMEOUT loading'); phase = 'done'
    end
  elseif phase == 'settle' then
    if t > (cfg.settle or 30) then
      if cfg.mode == 'fly' then
        pcall(function() commands.setFreeCamera() end)
        if rawget(_G, 'ticino_stream') and ticino_stream.followCamera then ticino_stream.followCamera(true) end
      else
        local veh = getPlayerVehicle(0)
        if cfg.start then veh:setPositionRotation(cfg.start[1], cfg.start[2], ground(cfg.start[1], cfg.start[2]) + 0.5, 0, 0, 0, 1) end
        aiDrive()
      end
      out('run ' .. cfg.mode .. ', mem ' .. string.format('%.0f', memMB()) .. ' MB')
      phase, t, tTotal = 'run', 0, 0
    end
  elseif phase == 'run' then
    tTotal = tTotal + dt
    if cfg.mode == 'fly' then
      local x, y, dx, dy = pointAt((cfg.speed or 33) * tTotal)
      local z = ground(x, y) + (cfg.height or 2)
      local q = quatFromDir(vec3(dx, dy, 0), vec3(0, 0, 1))
      pcall(function() core_camera.setPosRot(0, x, y, z, q.x, q.y, q.z, q.w) end)
      px, py, kmh = x, y, (cfg.speed or 33) * 3.6
    elseif #frames % 10 == 0 then
      local veh = getPlayerVehicle(0)
      if veh then
        local p, v = veh:getPosition(), veh:getVelocity()
        px, py, kmh = p.x, p.y, v:length() * 3.6
      end
    end
    if cfg.mode == 'ai' and kmh < 2 and math.floor(tTotal / 20) ~= math.floor((tTotal - dt) / 20) then aiDrive() end
    frames[#frames + 1] = { tTotal, dt * 1000, px, py, kmh, wallLast }
    if math.floor(tTotal / 30) ~= math.floor((tTotal - dt) / 30) then
      out(string.format('t=%.0f at %.0f %.0f %.0f km/h, %d frames, mem %.0f MB', tTotal, px, py, kmh, #frames, memMB()))
    end
    if tTotal > (cfg.seconds or 600) then
      summary(); out('DONE'); phase = 'done'
    end
  end
end

M.onUpdate = onUpdate
return M
