-- Test traffico AI magliaso_pura v3.2 nightly (issue #83). Avvio:
--   BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext traffico_test
-- Scrive in <user>/traffico_test/ : csv per punto, nav_<punto>.json, shots/, settings_orig.json, status.txt, done.txt
local M = {}
local OUT = 'traffico_test/'
local TAG = 'traffico_test'
local started = false
local POINT_SECONDS = 240
local SAMPLE_DT = 0.2

local samp = nil -- {name=, rows={}, t=0, acc=0}
local HEADER = 'point,t,id,x,y,z,yaw_deg,speed,damage,n1,n2,road_dist,oneway,wrongway,drivability,rtype,state\n'

local function L(msg) log('I', TAG, msg) end
local function status(msg) writeFile(OUT .. 'status.txt', os.date('%H:%M:%S') .. ' ' .. msg .. '\n') L(msg) end

local function groundZ(x, y)
  local top = 1500
  local ok, d = pcall(castRayStatic, vec3(x, y, top), vec3(0, 0, -1), 3000)
  if ok and d and d > 0 and d < 3000 then return top - d end
  if core_terrain and core_terrain.getTerrainHeight then
    local h = core_terrain.getTerrainHeight(vec3(x, y, 0))
    if h then return h end
  end
  return 300
end

local function flush()
  if not samp then return end
  writeFile(OUT .. 'traffic_' .. samp.name .. '.csv', HEADER .. table.concat(samp.rows))
end

local function aiIds()
  local ids, player = {}, be:getPlayerVehicleID(0)
  local list = gameplay_traffic.getTrafficAiVehIds() or {}
  for _, id in ipairs(list) do
    if id ~= player and be:getObjectByID(id) then ids[#ids + 1] = id end
  end
  return ids
end

local function sample()
  local nodes = map.getMap().nodes
  local tdata = gameplay_traffic.getTrafficData() or {}
  for _, id in ipairs(aiIds()) do
    local o = map.objects[id]
    local obj = be:getObjectByID(id)
    if obj then
      local p = obj:getPosition()
      local v = obj:getVelocity()
      local dir = obj:getDirectionVector()
      local yaw = math.deg(math.atan2(dir.y, dir.x))
      local dmg = o and o.damage or -1
      local n1, n2, d = map.findClosestRoad(p)
      local oneway, wrong, driv, rtype = 0, 0, '', ''
      if n1 and n2 and nodes[n1] and nodes[n1].links[n2] then
        local link = nodes[n1].links[n2]
        driv = link.drivability or ''
        rtype = link.type or ''
        if link.oneWay then
          oneway = 1
          local a, b = nodes[link.inNode], nodes[link.outNode]
          if a and b and v:length() > 1 then
            local e = b.pos - a.pos
            if e.x * dir.x + e.y * dir.y < 0 then wrong = 1 end
          end
        end
      end
      local st = tdata[id] and tdata[id].state or ''
      samp.rows[#samp.rows + 1] = string.format('%s,%.2f,%d,%.2f,%.2f,%.2f,%.1f,%.2f,%.0f,%s,%s,%.2f,%d,%d,%s,%s,%s\n',
        samp.name, samp.t, id, p.x, p.y, p.z, yaw, v:length(), dmg, tostring(n1 or ''), tostring(n2 or ''), d or -1,
        oneway, wrong, tostring(driv), tostring(rtype), tostring(st))
    end
  end
end

M.onUpdate = function(dtReal)
  if not samp then return end
  samp.acc = samp.acc + dtReal
  samp.t = samp.t + dtReal
  if samp.acc >= SAMPLE_DT then
    samp.acc = samp.acc - SAMPLE_DT
    if samp.acc > SAMPLE_DT then samp.acc = 0 end
    local ok, err = pcall(sample)
    if not ok then L('sample error ' .. tostring(err)) end
  end
end

local function dumpNav(name, P, r)
  local nodes = map.getMap().nodes
  local out = {}
  for nid, n in pairs(nodes) do
    local dx, dy = n.pos.x - P.x, n.pos.y - P.y
    if dx * dx + dy * dy < r * r then
      local links = {}
      for oid, l in pairs(n.links) do
        links[tostring(oid)] = {oneWay = l.oneWay or false, inNode = tostring(l.inNode), outNode = tostring(l.outNode),
          drivability = l.drivability, type = l.type, lanes = l.lanes, speedLimit = l.speedLimit, hiddenInNavi = l.hiddenInNavi or false}
      end
      out[tostring(nid)] = {pos = {n.pos.x, n.pos.y, n.pos.z}, radius = n.radius, links = links}
    end
  end
  jsonWriteFile(OUT .. 'nav_' .. name .. '.json', out, false)
end

local function placeNear(P, ids, rmin, rmax)
  local nodes = map.getMap().nodes
  local cands = {}
  for nid, n in pairs(nodes) do
    local dx, dy = n.pos.x - P.x, n.pos.y - P.y
    local d2 = dx * dx + dy * dy
    if d2 > rmin * rmin and d2 < rmax * rmax then
      for oid, l in pairs(n.links) do
        if tostring(nid) < tostring(oid) and nodes[oid] and (l.drivability or 1) >= 0.5 and l.type ~= 'private' and not l.hiddenInNavi
           and (nodes[oid].pos - n.pos):length() > 4 then
          cands[#cands + 1] = {nid, oid}
        end
      end
    end
  end
  for i = #cands, 2, -1 do local j = math.random(i) cands[i], cands[j] = cands[j], cands[i] end
  local used, k = {}, 0
  for _, id in ipairs(ids) do
    local placed = false
    while k < #cands and not placed do
      k = k + 1
      local a, b = cands[k][1], cands[k][2]
      local pos = (nodes[a].pos + nodes[b].pos) * 0.5
      local far = true
      for _, u in ipairs(used) do if (u - pos):length() < 25 then far = false break end end
      if far then
        local dir = (nodes[b].pos - nodes[a].pos):normalized()
        local ok, err = pcall(function()
          local np, nd = gameplay_traffic_trafficUtils.finalizeSpawnPoint(pos, dir, a, b, {legalDirection = true})
          local rot = quatFromDir(nd, map.surfaceNormal(np))
          gameplay_traffic.respawnVehicle(id, np, rot)
          used[#used + 1] = vec3(np)
        end)
        if ok then placed = true else L('place error ' .. tostring(err)) end
      end
    end
    if not placed then L('no place for ' .. id) end
  end
  L(string.format('placed %d cars near %.0f,%.0f (%d candidate links)', #used, P.x, P.y, #cands))
end

local function setCam(P, back, height, yawDeg)
  local yr = math.rad(yawDeg)
  local cx, cy = P.x - math.cos(yr) * back, P.y - math.sin(yr) * back
  local cz = math.max(groundZ(cx, cy), P.z) + height
  local cpos = vec3(cx, cy, cz)
  local dir = (P - cpos):normalized()
  local q = quatFromDir(dir, vec3(0, 0, 1))
  commands.setFreeCamera()
  core_camera.setPosRot(0, cpos.x, cpos.y, cpos.z, q.x, q.y, q.z, q.w)
end

local function shot(name)
  local dir = OUT .. 'shots/'
  if not FS:directoryExists(dir) then FS:directoryCreate(dir, true) end
  pcall(function() require('screenshot').createScreenshotTracked({filename = dir .. name, writeJPG = true, superSampling = 1}) end)
end

local function snapNode(pos)
  local n1, n2 = map.findClosestRoad(pos)
  local nodes = map.getMap().nodes
  if n1 and nodes[n1] then
    local a = nodes[n1].pos
    local b = n2 and nodes[n2] and nodes[n2].pos or a
    return ((a - pos):length() < (b - pos):length()) and vec3(a) or vec3(b), n1
  end
  return pos, nil
end

local function run()
  if started then return end
  started = true
  if not FS:directoryExists(OUT) then FS:directoryCreate(OUT, true) end
  core_jobsystem.create(function(job)
    status('world ready, attendo 25 s')
    job.sleep(25)
    -- impostazioni
    local keys = {'AudioMasterVol', 'fpsLimitEnabled', 'fpsLimit'}
    local orig = {}
    local defaults = {AudioMasterVol = 1.0, fpsLimitEnabled = false, fpsLimit = 60}
    for _, k in ipairs(keys) do
      local v = settings.getValue(k)
      if v == nil then v = defaults[k] end
      orig[k] = v
    end
    jsonWriteFile(OUT .. 'settings_orig.json', orig, true)
    settings.setValue('AudioMasterVol', 0)
    settings.setValue('fpsLimitEnabled', true)
    settings.setValue('fpsLimit', 30)
    L('settings set: master 0, fps 30 (orig ' .. dumps(orig) .. ')')
    pcall(function() ui_visibility.set(false) end)

    map.assureLoad()
    local nodes = map.getMap().nodes
    -- punti
    local agno = scenetree.findObject('spawn_agno')
    local agnoPos = agno and vec3(agno:getPosition()) or vec3(0, 0, 0)
    local agnoNode, agnoName = snapNode(agnoPos)
    L(string.format('spawn_agno %.1f,%.1f,%.1f -> node %s %.1f,%.1f', agnoPos.x, agnoPos.y, agnoPos.z, tostring(agnoName), agnoNode.x, agnoNode.y))
    local function P(x, y) return vec3(x, y, groundZ(x, y)) end
    local points = {
      {name = 'A_rotonda_magliaso', pos = P(772, -1125), back = 70, h = 75, yaw = 60},
      {name = 'B_cantonale_vicolo', pos = P(684, -1021), back = 60, h = 60, yaw = 30},
      {name = 'C_agno_centro', pos = vec3(agnoNode.x, agnoNode.y, agnoNode.z), back = 70, h = 75, yaw = 45},
      {name = 'D_tornanti', pos = P(-206, -220), back = 50, h = 110, yaw = 90},
    }
    local pinfo = {}
    for _, p in ipairs(points) do pinfo[p.name] = {p.pos.x, p.pos.y, p.pos.z} end
    pinfo.spawn_agno = {agnoPos.x, agnoPos.y, agnoPos.z}
    pinfo.spawn_agno_node = agnoName
    jsonWriteFile(OUT .. 'points.json', pinfo, true)
    for _, p in ipairs(points) do pcall(dumpNav, p.name, p.pos, 250) end

    -- traffico
    status('setupTraffic 12')
    local ok, err = pcall(gameplay_traffic.setupTraffic, 12)
    if not ok then L('setupTraffic error ' .. tostring(err)) end
    local w = 0
    while gameplay_traffic.getState() ~= 'on' and w < 180 do job.sleep(1) w = w + 1 end
    L('traffic state ' .. tostring(gameplay_traffic.getState()) .. ' after ' .. w .. ' s, ai ' .. #aiIds())
    job.sleep(3)

    for _, p in ipairs(points) do
      status('punto ' .. p.name)
      setCam(p.pos, p.back, p.h, p.yaw)
      gameplay_traffic.setFocus('custom', {pos = p.pos, dir = core_camera.getForward(), speed = 0, auto = false})
      placeNear(p.pos, aiIds(), 15, 180)
      job.sleep(2)
      samp = {name = p.name, rows = {}, t = 0, acc = 0}
      local t = 0
      local nshot = 0
      while t < POINT_SECONDS do
        if t % 30 == 2 then
          shot(string.format('%s_%03d', p.name, t))
          nshot = nshot + 1
          flush()
          local moving, n = 0, 0
          for _, id in ipairs(aiIds()) do
            n = n + 1
            local o = be:getObjectByID(id)
            if o and o:getVelocity():length() > 1 then moving = moving + 1 end
          end
          L(string.format('%s t=%d moving %d/%d', p.name, t, moving, n))
        end
        job.sleep(1)
        t = t + 1
      end
      flush()
      samp = nil
    end

    status('fine tour, ripristino impostazioni')
    for k, v in pairs(orig) do settings.setValue(k, v) end
    pcall(function() ui_visibility.set(true) end)
    job.sleep(3)
    writeFile(OUT .. 'done.txt', 'done ' .. os.date('%H:%M:%S'))
    L('DONE')
    job.sleep(2)
    shutdown(0)
  end)
end

M.onWorldReadyState = function(state) if state == 2 then run() end end
return M
