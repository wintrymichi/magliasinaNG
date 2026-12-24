-- MagliasinaNG v3.6, tyre punctures (issue #15): a car slides over the same edges with and without the invisible ramps.
-- Test file, not in any mod: kit.ps1 installs it as <user>/lua/ge/extensions/mnggomme.lua and removes it at the end.
--
-- Start:  Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mnggomme
-- Reads   <user>/mnggomme/plan.json (make_plan.py) and <user>/mnggomme/run.json {label}
-- Writes  <user>/mnggomme/out/<label>/throws.csv, log.txt, done.txt
--
-- michi's rules: audio 0, 30 fps. The settings changed here are put back at the end; kit.ps1 also puts the files back.
local M = {}

local ROOT = 'mnggomme/'
local plan, run, out
local lines, rows, started, saved, answer = {}, {}, false, nil, nil

local function say(s)
  lines[#lines + 1] = os.date('%H:%M:%S ') .. s
  log('I', 'mnggomme', s)
  pcall(writeFile, out .. 'log.txt', table.concat(lines, '\n') .. '\n')
end

local function readJson(path)                     -- also with the mark Windows PowerShell writes at the start
  local s = readFile(path)
  if not s then return nil end
  if s:sub(1, 3) == '\239\187\191' then s = s:sub(4) end
  local ok, v = pcall(jsonDecode, s)
  return ok and v or nil
end

local KEYS = { 'AudioMasterVol', 'fpsLimitEnabled', 'fpsLimit', 'fpsLimitBackgroundEnabled', 'fpsLimitBackground', 'enableCrashCam' }

local function quiet(on)
  if on and not saved then
    saved = {}
    for _, k in ipairs(KEYS) do saved[k] = settings.getValue(k) end
    settings.setValue('AudioMasterVol', 0)
    settings.setValue('fpsLimitEnabled', true)
    settings.setValue('fpsLimit', 30)
    settings.setValue('fpsLimitBackgroundEnabled', true)
    settings.setValue('fpsLimitBackground', 30)
    settings.setValue('enableCrashCam', false)      -- (its slow motion would end a throw early)
  elseif not on and saved then
    for _, k in ipairs(KEYS) do if saved[k] ~= nil then settings.setValue(k, saved[k]) end end
    saved = nil
  end
end

local function waiting()                          -- what the loader of the level still has to do
  local s = rawget(_G, 'magliaso_stream')
  local ok, st = pcall(function() return s.status() end)
  if not ok or type(st) ~= 'table' or not st.on then return 0 end
  return (st.tilesToRead or 0) + (st.toMake or 0) + (st.toDelete or 0) + (st.missing or 0)
end

local function ready(job, most)
  local t, calm = 0, 0
  while t < most and calm < 3 do
    calm = waiting() == 0 and calm + 1 or 0
    job.sleep(0.5)
    t = t + 0.5
  end
end

------------------------------------------------------------------------------------------ the car
-- answered by the vehicle: "deflated,broken,damage"
local ASK = [[
  local d, b = 0, 0
  for _, w in pairs(wheels.wheels) do
    if w.isTireDeflated then d = d + 1 end
    if w.isBroken then b = b + 1 end
  end
  obj:queueGameEngineLua(string.format('extensions.mnggomme.tell("%d,%d,%.0f")', d, b, beamstate.damage or 0))
]]

function M.tell(s) answer = s end

local function ask(job, v)
  answer = nil
  v:queueLuaCommand(ASK)
  local t = 0
  while not answer and t < 5 do job.sleep(0.1); t = t + 0.1 end
  return answer or '-1,-1,-1'
end

local function throw(job, v, variant, i, p, kmh)
  local d = vec3(p.dir[1], p.dir[2], 0)
  local a = math.rad(plan.drift) * (i % 2 == 0 and 1 or -1)
  local h = vec3(d.x * math.cos(a) - d.y * math.sin(a), d.x * math.sin(a) + d.y * math.cos(a), 0)
  local at = vec3(p.at[1], p.at[2], p.start_z) - d * plan.back
  local up = map.surfaceNormal(at, 1.4)            -- the car lies on the slope
  h = h - up * h:dot(up)
  local q = quatFromDir(-h, up)                    -- (a car looks along -y)
  local lift = v:getInitialNodePosition(v:getRefNodeId()).z - v.initialNodePosBB.minExtents.z + 0.05
  v:setPosRot(at.x, at.y, at.z + lift, q.x, q.y, q.z, q.w)
  v:resetBrokenFlexMesh()
  v:queueLuaCommand('if hydros then hydros.enableVibration = false hydros.enableFFB = false end')
  v:queueLuaCommand('input.event("parkingbrake", 1, 2)')
  job.sleep(0.5)
  ready(job, 30)
  job.sleep(1.2)
  local before = ask(job, v)
  -- collision height 3 cm before the edge: with a ramp it is higher
  local r = vec3(p.at[1] - d.x * 0.03, p.at[2] - d.y * 0.03, p.at[3] + 0.6)
  local below = castRayStatic(r, vec3(0, 0, -1), 5)
  v:queueLuaCommand('input.event("parkingbrake", 0, 2) if controller.mainController then controller.mainController.shiftToGearIndex(0) end')
  job.sleep(0.1)
  -- it slides to the edge: 7 m/s2 over the way there on top of the speed at the edge
  local s = math.sqrt((kmh / 3.6) ^ 2 + 2 * 7 * math.max(plan.back - 2, 0))
  local at0, hp = v:getPosition(), hptimer()
  v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 0, d.x * s, d.y * s, s * (p.at[3] - p.start_z) / plan.back)
  local edge, high, last, top = -1, 0, 0, vec3(p.at[1], p.at[2], p.at[3])
  while hp:stop() < 6000 do                        -- every frame
    job.sleep(0.001)
    local pos, speed = v:getPosition(), v:getVelocity():length()
    local w = (pos - top):dot(d)
    if w < -2 then last, high = speed * 3.6, pos.z - top.z elseif edge < 0 then edge = last end
    if w > 5 or (hp:stop() > 700 and speed < 0.5) then break end
  end
  v:applyClusterVelocityScaleAdd(v:getRefNodeId(), 0, 0, 0, 0)     -- all wheels are over: what comes later does not count
  job.sleep(0.3)
  local gone = (v:getPosition() - top):dot(d)
  rows[#rows + 1] = string.format('%s,%s,%.3f,%d,%.3f,%.1f,%.1f,%.2f,%.2f,%.2f,%s,%s', variant, p.name, p.lip, kmh,
    below - 0.6, edge, gone, high, math.sqrt((at0.x - at.x) ^ 2 + (at0.y - at.y) ^ 2), simTimeAuthority.getReal(), before, ask(job, v))
  pcall(writeFile, out .. 'throws.csv',
    'variant,place,lip,kmh,down_to_ground,speed_at_edge,end_past_edge,height_at_edge,drift_before,game_speed,deflated0,broken0,damage0,deflated,broken,damage\n' .. table.concat(rows, '\n') .. '\n')
end

local function throws(job, variant)
  for i, p in ipairs(plan.places) do
    for _, kmh in ipairs(plan.speeds) do
      local v = getPlayerVehicle(0)
      if not v then say('no car') return end
      throw(job, v, variant, i, p, kmh)
    end
    if i % 6 == 0 then say(variant .. ': ' .. i .. ' of ' .. #plan.places .. ' places') end
  end
  local n, flat = 0, 0
  for _, r in ipairs(rows) do
    local f = {}
    for w in (r .. ','):gmatch('(.-),') do f[#f + 1] = w end
    -- counts: reached the edge, went over it, started whole
    if f[1] == variant and tonumber(f[14]) >= 0 and tonumber(f[11]) == 0 and tonumber(f[6]) > 0 and tonumber(f[7]) > 2 then
      n = n + 1
      if tonumber(f[14]) > 0 then flat = flat + 1 end
    end
  end
  say(string.format('%s: %d good throws, %d with a flat tyre', variant, n, flat))
end

local function ramps()                            -- the ramps now in the level
  local all = {}
  for _, name in ipairs(scenetree.findClassObjects('TSStatic') or {}) do
    local o = scenetree.findObject(name)
    if o and tostring(o.shapeName):find('/roads/ramps/', 1, true) then
      all[#all + 1] = o
    end
  end
  return all
end

local function dropRamps()
  local all = ramps()
  for _, o in ipairs(all) do o:delete() end
  be:reloadCollision()
  return #all
end

local function start()
  if started then return end
  started = true
  plan, run = readJson('/' .. ROOT .. 'plan.json'), readJson('/' .. ROOT .. 'run.json') or {}
  out = ROOT .. 'out/' .. (run.label or 'x') .. '/'
  if not FS:directoryExists(out) then FS:directoryCreate(out, true) end
  if not plan then say('no plan.json') return end
  say('start, game ' .. tostring(beamng_versiond or '?'))
  core_jobsystem.create(function(job)
    local ok, err = pcall(function()
      quiet(true)
      job.sleep(20.0)
      pcall(function() guihooks.trigger('ChangeState', { state = 'play' }) end)
      ready(job, 120)
      local found = #ramps()                       -- (before half an hour of throws)
      say('ramps in the level: ' .. found)
      if found ~= plan.ramps then error('not the ramps of the plan') end
      core_vehicles.replaceVehicle('etk800', {})
      job.sleep(8.0)
      pcall(function() commands.setGameCamera() end)
      throws(job, 'ramps')
      local gone = dropRamps()
      say('ramps taken out: ' .. gone)
      if gone ~= plan.ramps then error('the ramps are still there (or the zip has none)') end
      job.sleep(10.0)
      throws(job, 'none')
    end)
    if not ok then say('FAILED: ' .. tostring(err)) end
    quiet(false)
    say('end')
    pcall(writeFile, out .. 'done.txt', 'done\n')
    job.sleep(3.0)
    if run.quit ~= false then shutdown(0) end
  end)
end

M.onClientPostStartMission = function() start() end
M.onWorldReadyState = function(state) if state == 2 then start() end end
return M
