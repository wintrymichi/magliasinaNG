-- Temporary test (removed after the runs): load Ticino at a spawn point, then fly the free camera 2 m above the
-- ground along a route at SPEED m/s (the streamer follows the camera) and record what happened.
-- Route and speed come from /ticinotest/route.json: { "spawn": "...", "speed": 20, "seconds": 300, "points": [[x, y], ...] }
-- Results: /ticinotest/out.txt (the streamer writes /ticino_frames.csv and /ticino_perf.csv itself).
local M = {}

local phase, t, lines, route, legs, total = 'menu', 0, {}, nil, nil, 0

local function out(s)
  lines[#lines + 1] = os.date('%H:%M:%S') .. ' ' .. s
  pcall(writeFile, '/ticinotest/out.txt', table.concat(lines, '\n') .. '\n')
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

local function ground(x, y)
  local ok, h = pcall(function() return be:getSurfaceHeightBelow(vec3(x, y, 3000)) end)
  if ok and type(h) == 'number' and h > -1000 then return h end
  ok, h = pcall(function() return core_terrain.getTerrainHeight(vec3(x, y, 0)) end)
  if ok and type(h) == 'number' then return h end
  return 300
end

-- Texture warm-up: one small double-sided quad per material of /ticinotest/mats.txt in front of the camera, drawn for
-- WARM_FRAMES frames, so that the game cooks their textures (/temp/...dds) now and not while driving.
local WARM_FRAMES = 240
local warm = nil
local function warmStart()
  local mats = {}
  for l in (readFile('/ticinotest/mats.txt') or ''):gmatch('[^\r\n]+') do mats[#mats + 1] = l end
  local p, fwd = core_camera.getPosition(), core_camera.getForward()
  fwd = vec3(fwd.x, fwd.y, fwd.z):normalized()
  local right = fwd:cross(vec3(0, 0, 1)):normalized()
  local up = right:cross(fwd):normalized()
  local cols, step, s = 30, 0.25, 0.11
  local rows = math.ceil(#mats / cols)
  warm = { ids = {}, frames = 0, n = #mats, failed = 0 }
  for k, name in ipairs(mats) do
    local c, r = (k - 1) % cols, math.floor((k - 1) / cols)
    local centre = p + fwd * 8 + right * ((c - cols / 2) * step) + up * ((r - rows / 2) * step)
    local corners = { right * (-s) + up * (-s), right * s + up * (-s), right * s + up * s, right * (-s) + up * s }
    local verts, fv = {}, {}
    for i, v in ipairs(corners) do
      verts[i] = { x = v.x, y = v.y, z = v.z }
      fv[i] = { v = i - 1, n = 0, u = i - 1 }
    end
    local ok, err = pcall(function()
      local o = createObject('ProceduralMesh')
      o:registerObject('ticinotest_warm_' .. k)
      o.canSave = false
      o:createMesh({ { { verts = verts, normals = { { x = -fwd.x, y = -fwd.y, z = -fwd.z } },
        uvs = { { u = 0, v = 1 }, { u = 1, v = 1 }, { u = 1, v = 0 }, { u = 0, v = 0 } },
        faces = { fv[1], fv[2], fv[3], fv[1], fv[3], fv[4], fv[1], fv[3], fv[2], fv[1], fv[4], fv[3] },
        material = name } } })
      o:setPosition(centre)
      warm.ids[#warm.ids + 1] = o:getID()
    end)
    if not ok then
      warm.failed = warm.failed + 1
      if warm.failed <= 3 then out('warm quad failed: ' .. name .. ' ' .. tostring(err)) end
    end
  end
  out(string.format('texture warm-up: %d quads, %d failed', #warm.ids, warm.failed))
end

local function warmEnd()
  for _, id in ipairs(warm.ids) do
    local o = scenetree.findObjectById(id)
    if o then o:delete() end
  end
  out('texture warm-up done after ' .. warm.frames .. ' frames')
end

local camOk = true
local function placeCamera(x, y, dx, dy)
  local z = ground(x, y) + 2
  local q = quatFromDir(vec3(dx, dy, 0), vec3(0, 0, 1))
  local ok, err = pcall(function() core_camera.setPosRot(0, x, y, z, q.x, q.y, q.z, q.w) end)
  if not ok and camOk then
    camOk = false
    out('camera setPosRot failed: ' .. tostring(err) .. ' (streaming focus only)')
  end
  if not camOk then ticino_stream.setFocus(x, y) end
end

local function onUpdate(dtReal)
  local dt = dtReal or 0
  t = t + dt
  if phase == 'menu' and t > 5 then
    route = jsonReadFile('/ticinotest/route.json')
    legs = {}
    for i = 2, #route.points do
      local a, b = route.points[i - 1], route.points[i]
      local dx, dy = b[1] - a[1], b[2] - a[2]
      local len = math.sqrt(dx * dx + dy * dy)
      legs[#legs + 1] = { a = a, b = b, len = len, dx = dx / len, dy = dy / len }
      total = total + len
    end
    phase, t = 'loading', 0
    local ok, err = pcall(function()
      if freeroam_freeroam.spawningOptionsHelper then freeroam_freeroam.spawningOptionsHelper.trafficMode = 'disabled' end
      return freeroam_freeroam.startFreeroamByName('ticino', route.spawn)
    end)
    out(string.format('startFreeroamByName %s %s, route %.0f m at %s m/s', tostring(ok), tostring(err), total, tostring(route.speed)))
  elseif phase == 'loading' then
    local s = ticino_stream and ticino_stream.status and ticino_stream.status()
    if type(s) == 'table' and s.moves and s.moves >= 1 and t > 25 and route.ai then
      -- a real drive: the player's car driven by the AI (random roads, legal speed), the streamer follows the car
      local veh = getPlayerVehicle(0)
      if veh then
        veh:queueLuaCommand('ai.setMode("random"); ai.setSpeedMode("' .. (route.speedMode or 'legal') .. '"); ai.setAggression(' .. (route.aggression or 0.4) .. ')')
      end
      out('ready: AI drive ' .. tostring(veh ~= nil))
      phase, t = 'ai', 0
      return
    end
    if type(s) == 'table' and s.moves and s.moves >= 1 and t > 25 then
      pcall(function() commands.setFreeCamera() end)
      ticino_stream.followCamera(true)
      if route.dropAIRoads then
        local ok, res = pcall(ticino_stream.dropAIRoads)
        out('dropAIRoads: ' .. tostring(ok) .. ' ' .. tostring(res))
      end
      local x, y, dx, dy = pointAt(0)
      placeCamera(x, y, dx, dy)
      out(string.format('ready: window %s, camera at %.0f %.0f', dumps and dumps(s.window) or '', x, y))
      phase, t = 'warm', 0
    elseif t > 400 then
      out('TIMEOUT loading: ' .. tostring(s))
      phase = 'done'
    end
  elseif phase == 'warm' then
    -- the first camera position is a jump for the streamer: wait till it settles
    local x, y, dx, dy = pointAt(0)
    placeCamera(x, y, dx, dy)
    if t > 20 then
      if route.warmTextures and not warm then
        warmStart()
      elseif warm and warm.frames < WARM_FRAMES then
        warm.frames = warm.frames + 1
        if warm.frames >= WARM_FRAMES then warmEnd() end
      else
        if route.hold then phase, t = 'hold', 0; out('hold'); return end
        if route.seconds == 0 then out('DONE'); phase = 'done'; return end
        phase, t = 'fly', 0
        out('fly')
      end
    end
  elseif phase == 'ai' then
    if math.floor(t / 10) ~= math.floor((t - dt) / 10) then
      local veh = getPlayerVehicle(0)
      local s = ticino_stream.status()
      local o = s.objects or {}
      if veh then
        local p, v = veh:getPosition(), veh:getVelocity()
        local g = ground(p.x, p.y + 0.0)
        local okG, gb = pcall(function() return be:getSurfaceHeightBelow(vec3(p.x, p.y, p.z + 1.5)) end)
        out(string.format('t=%.0f car %.0f %.0f z=%.1f below=%.1f speed=%.0f km/h moves=%s colTris=%s colCells=%s%s', t,
          p.x, p.y, p.z, okG and gb or -1, v:length() * 3.6, tostring(s.moves), tostring(o.colTris), tostring(o.colCells),
          (okG and gb and p.z < gb - 3) and ' BELOW SURFACE' or ''))
        if not M.lastP then M.lastP = p end
      end
    end
    if t > (route.seconds or 300) then
      out('DONE')
      phase = 'done'
    end
  elseif phase == 'hold' then
    -- a fixed view for a screenshot: { x, y, height above ground, look at x, look at y } (the script captures at SNAP)
    local h = route.hold
    local z = ground(h[1], h[2]) + h[3]
    local tz = ground(h[4], h[5])
    local q = quatFromDir(vec3(h[4] - h[1], h[5] - h[2], tz - z), vec3(0, 0, 1))
    pcall(function() core_camera.setPosRot(0, h[1], h[2], z, q.x, q.y, q.z, q.w) end)
    if t > 12 and not M.snapped then
      M.snapped = true
      out('SNAP')
    elseif t > 20 then
      out('DONE')
      phase = 'done'
    end
  elseif phase == 'fly' then
    local d = (route.speed or 20) * t
    local x, y, dx, dy = pointAt(d)
    placeCamera(x, y, dx, dy)
    if math.floor(t / 10) ~= math.floor((t - dt) / 10) then
      local s = ticino_stream.status()
      local o, f = s.objects or {}, s.forest or {}
      out(string.format('t=%.0f d=%.0f moves=%s live=%s colliders=%s colTris=%s trees=%s queued=%s/%s', t, d,
        tostring(s.moves), tostring(o.live), tostring(o.colliders), tostring(o.colTris), tostring(f.items),
        tostring(o.queued), tostring(f.queued)))
    end
    if t > (route.seconds or 300) or d > total then
      out('DONE')
      phase = 'done'
    end
  end
end

M.onUpdate = onUpdate
return M
