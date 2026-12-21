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


-- ------------------------------------------------------------------ stand: what a terrain swap costs, part by part
-- route.stand = { settle = s, reps = n, gap = s }: the camera stands still; after `settle` seconds each action runs
-- `reps` times, `gap` seconds apart, and the next FRAMES frame times are kept:
--   none  nothing (the control)
--   ter   the same window's .ter again under a new name (setField terrainFile + postApply: the engine rebuilds cells and
--         the GPU data of the block, the base colour map stays)
--   base  the same base colour map again under a new name on the streamed terrain materials (the engine repacks it)
--   both  ter and base in one frame (what a real move does, without the streamer's own Lua)
-- The copies are made one frame BEFORE the action (not measured) and removed at the end.
local FRAMES = 6
local unpack = unpack or table.unpack
local ACTIONS = { 'none', 'ter', 'base', 'both' }
local sd = nil

local function copyFile(src, dst)
  local ok = pcall(function() return FS:copyFile(src, dst) end)
  if ok and FS:fileExists(dst) then return true end
  local data = readFile(src)
  return data ~= nil and writeFile(dst, data) and FS:fileExists(dst)
end

local function cacheCount()
  local ok, l = pcall(function() return FS:findFiles('/temp/art/terrainMaterialCache/', '*.dds', 0, false, false) end)
  return ok and l and #l or -1
end

local function standInit()
  local names = scenetree.findClassObjects('TerrainBlock') or {}
  local tb = names[1] and scenetree.findObject(names[1])
  local mats, nMats, base = {}, 0, nil
  for _, name in ipairs(scenetree.findClassObjects('TerrainMaterial') or {}) do
    local m = scenetree.findObject(name)
    if m then
      nMats = nMats + 1
      local b = m:getField('baseColorBaseTex', 0) or ''
      if b:find('/temp/ticino/', 1, true) then mats[#mats + 1] = m; base = base or b end
    end
  end
  sd = { tb = tb, ter0 = tb and tb:getField('terrainFile', 0), base0 = base, mats = mats, made = {}, rows = {},
         step = 0, n = 0, wait = 0, rec = nil, lastDt = {} }
  out(string.format('stand: %d TerrainBlock(s), terrainFile %s, %d terrain materials, %d with the streamed base %s, '
    .. '%d cache dds', #names, tostring(sd.ter0), nMats, #mats, tostring(base), cacheCount()))
  return tb ~= nil and sd.ter0 ~= nil
end

local function standPrep(action)
  sd.n = sd.n + 1
  local p = {}
  if action == 'ter' or action == 'both' then
    p.ter = sd.ter0:gsub('%.ter$', '') .. '_stand' .. sd.n .. '.ter'
    if not copyFile(sd.ter0, p.ter) then out('stand: copy failed ' .. p.ter); p.ter = nil end
    sd.made[#sd.made + 1] = p.ter
  end
  if (action == 'base' or action == 'both') and sd.base0 then
    p.base = sd.base0:gsub('%.png$', '') .. '_stand' .. sd.n .. '.png'
    if not copyFile(sd.base0, p.base) then out('stand: copy failed ' .. p.base); p.base = nil end
    sd.made[#sd.made + 1] = p.base
  end
  return p
end

local function standAct(p)
  local okT, tm = pcall(function() return hptimer() end)
  if okT and tm then tm:stopAndReset() end
  local t0 = os.clock()
  if p.base then for _, m in ipairs(sd.mats) do m:setField('baseColorBaseTex', 0, p.base) end end
  if p.ter then
    sd.tb:setField('terrainFile', 0, p.ter)
    sd.tb:postApply()
  end
  if okT and tm then return tm:stopAndReset() end
  return (os.clock() - t0) * 1000
end

local function median(v)
  local c = {}
  for i, x in ipairs(v) do c[i] = x end
  table.sort(c)
  return #c > 0 and c[math.floor((#c + 1) / 2)] or 0
end

local function standReport()
  local by = {}
  for _, r in ipairs(sd.rows) do
    by[r.action] = by[r.action] or { extra = {}, worst = {}, lua = {}, dds = 0 }
    local b = by[r.action]
    b.extra[#b.extra + 1], b.worst[#b.worst + 1], b.lua[#b.lua + 1] = r.extra, r.worst, r.lua
    b.dds = b.dds + r.dds
  end
  for _, a in ipairs(ACTIONS) do
    local b = by[a]
    if b then
      out(string.format('stand %-4s n=%d: extra ms over %d frames median %.1f max %.1f | worst frame median %.1f max %.1f '
        .. '| Lua call median %.1f | new cache dds %d', a, #b.extra, FRAMES, median(b.extra), math.max(unpack(b.extra)),
        median(b.worst), math.max(unpack(b.worst)), median(b.lua), b.dds))
    end
  end
end

local function standEnd()
  -- the streamer's own files back, then the copies away
  for _, m in ipairs(sd.mats) do m:setField('baseColorBaseTex', 0, sd.base0) end
  sd.tb:setField('terrainFile', 0, sd.ter0)
  sd.tb:postApply()
  sd.cleanIn = 10
end

local function standUpdate(dt, t)
  local route_ = route.stand
  local ms = dt * 1000
  if sd == nil then
    if t < (route_.settle or 120) then return end
    if not standInit() then out('stand: no TerrainBlock'); out('DONE'); return 'done' end
    sd.order = {}
    for _ = 1, route_.reps or 8 do for _, a in ipairs(ACTIONS) do sd.order[#sd.order + 1] = a end end
    sd.wait = route_.gap or 3
    return
  end
  if sd.cleanIn then
    sd.cleanIn = sd.cleanIn - 1
    if sd.cleanIn <= 0 then
      for _, f in ipairs(sd.made) do if f and FS:fileExists(f) then pcall(function() FS:removeFile(f) end) end end
      out('stand: copies removed, ' .. cacheCount() .. ' cache dds')
      out('DONE')
      return 'done'
    end
    return
  end
  -- ordinary frames between the actions: the baseline
  if not sd.rec then
    sd.lastDt[#sd.lastDt + 1] = ms
    if #sd.lastDt > 60 then table.remove(sd.lastDt, 1) end
    sd.wait = sd.wait - dt
    if sd.wait > 0 then return end
    sd.step = sd.step + 1
    local action = sd.order[sd.step]
    if not action then standReport(); standEnd(); return end
    if not sd.prep then sd.prep = standPrep(action); sd.step = sd.step - 1; return end  -- copies one frame before
    local before = cacheCount()
    local lua = standAct(sd.prep)
    sd.prep = nil
    sd.rec = { action = action, lua = lua, frames = {}, base = median(sd.lastDt), before = before }
    return
  end
  local r = sd.rec
  r.frames[#r.frames + 1] = ms
  if #r.frames >= FRAMES then
    local extra, worst = 0, 0
    for _, f in ipairs(r.frames) do extra = extra + math.max(0, f - r.base); worst = math.max(worst, f) end
    r.extra, r.worst = extra, worst
    r.dds = math.max(0, cacheCount() - r.before)
    out(string.format('stand %s #%d: frames %s (base %.1f ms), extra %.1f ms, Lua %.1f ms, new dds %d', r.action,
      #sd.rows + 1, table.concat((function() local o = {} for i, f in ipairs(r.frames) do o[i] = string.format('%.0f', f) end return o end)(), ' '),
      r.base, extra, r.lua, r.dds))
    sd.rows[#sd.rows + 1] = r
    sd.rec = nil
    sd.wait = route_.gap or 3
  end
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
        if route.stand then phase, t = 'stand', 0; out('stand'); return end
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
  elseif phase == 'stand' then
    local x, y, dx, dy = pointAt(0)
    placeCamera(x, y, dx, dy)
    if standUpdate(dt, t) == 'done' then phase = 'done' end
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
