-- The narrower rivers of the Ticino (GE extension 'ticino_rivers', modScript.lua): River objects made round the camera from
-- rivers.json (region_base.write_rivers) and dropped behind it, instead of some 4,000 of them in the scene all the time. The wide ones
-- (region_base.RIVER_BASE_W and more), seen from afar, stay in the base scene.
--
--   rivers.json  { radius, fields = what all have alike, rivers = { { name, nodes, ... }, ... } }
--
-- Console:  ticino_rivers.stats()   ticino_rivers.off()        settings/ticino.json "rivers": false makes none.

local M = {}
local pace = require('ticino/pace')      -- pace.busy: this frame changed the scene already (set by stream.lua)
local base = require('ticino/base')      -- index() and plan(): the grid and the ring of its sounds

M.LEVEL = 'ticino'
M.FILE = '/levels/ticino/rivers.json'
M.SETTINGS_FILE = '/settings/ticino.json'
M.RIVERS = true
M.RADIUS_M = 1800          -- the middle of a river (600 m long at most) this close to the camera: made
M.HYST_M = 300             -- ... and dropped beyond RADIUS_M + HYST_M
M.MOVE_M = 100             -- the set is looked at again once the camera moved this far
M.CELL_M = 1000
M.WAIT_FRAMES = 30         -- a river waits for a frame without other changes of the scene, but no longer than this

local data = nil           -- { fields, rivers, points, grid }
local live, liveCount = {}, 0
local lastXY, queue, waited = nil, nil, 0

local function log_(level, msg) if rawget(_G, 'log') then log(level, 'ticino', msg) else print(msg) end end

local function readJson(path)
  local text = FS:fileExists(path) and readFile(path)
  if not text then return nil end
  local ok, t = pcall(jsonDecode, text)
  if ok and type(t) == 'table' then return t end
  log_('W', path .. ' is not valid JSON: ignored')
end

-- the middle of a river's box
function M.middle(r)
  local x0, y0, x1, y1 = math.huge, math.huge, -math.huge, -math.huge
  for _, n in ipairs(r.nodes) do
    x0, x1, y0, y1 = math.min(x0, n[1]), math.max(x1, n[1]), math.min(y0, n[2]), math.max(y1, n[2])
  end
  return { (x0 + x1) / 2, (y0 + y1) / 2 }
end

-- the object as the level's items.level.json has it
function M.object(fields, r)
  local o = { class = 'River', __parent = 'MissionGroup', position = { r.nodes[1][1], r.nodes[1][2], r.nodes[1][3] } }
  for k, v in pairs(fields) do o[k] = v end
  for k, v in pairs(r) do o[k] = v end
  return o
end

local function make(i)
  local r = data.rivers[i]
  Sim.deserializeObjectsFromText('[' .. jsonEncode(M.object(data.fields, r)) .. ']', true, true)
  local o = scenetree.findObject(r.name)
  if not o then error('River ' .. tostring(r.name) .. ' was not made') end
  o.canSave = false
  live[i] = o:getID()
  liveCount = liveCount + 1
end

local function drop(i)
  local o = scenetree.findObjectById(live[i])
  live[i] = nil
  liveCount = liveCount - 1
  if o then o:delete() end
end

local function camXY()
  local cam = rawget(_G, 'core_camera')
  if cam and cam.getPositionXYZ then
    local ok, x, y = pcall(cam.getPositionXYZ)
    if ok and type(x) == 'number' then return x, y end
  end
end

-- one river made or dropped a frame
local function step()
  local x, y = camXY()
  if not x then return end
  if not lastXY or (x - lastXY[1]) ^ 2 + (y - lastXY[2]) ^ 2 > M.MOVE_M * M.MOVE_M then
    lastXY = { x, y }
    queue = base.plan(data.points, data.grid, M.CELL_M, live, x, y, M.RADIUS_M, M.HYST_M)
    queue.ai, queue.di = 1, 1
  end
  if not queue then return end
  if pace.busy and waited < M.WAIT_FRAMES then waited = waited + 1; return end
  waited = 0
  if queue.ai <= #queue.add then
    make(queue.add[queue.ai])
    queue.ai = queue.ai + 1
  elseif queue.di <= #queue.drop then
    drop(queue.drop[queue.di])
    queue.di = queue.di + 1
  else
    queue = nil
  end
end

local function clear() data, live, liveCount, lastXY, queue, waited = nil, {}, 0, nil, nil, 0 end

function M.off()
  for i, _ in pairs(live) do drop(i) end
  clear()
end

function M.stats()
  local s = { live = liveCount, rivers = data and #data.rivers or 0,
              queued = queue and (#queue.add - queue.ai + 1 + #queue.drop - queue.di + 1) or 0 }
  if rawget(_G, 'dump') then dump(s) end
  return s
end

function M.onClientPostStartMission(levelPath)
  clear()
  if type(levelPath) ~= 'string' or not levelPath:find('/levels/' .. M.LEVEL .. '/', 1, true) then return end
  local s = readJson(M.SETTINGS_FILE) or {}
  if s.rivers == false or not M.RIVERS then return end
  local d = readJson(M.FILE)
  if not d or type(d.rivers) ~= 'table' then return end
  if type(d.radius) == 'number' then M.RADIUS_M = d.radius end
  d.fields, d.points = d.fields or {}, {}
  for i, r in ipairs(d.rivers) do d.points[i] = M.middle(r) end
  d.grid = base.index(d.points, M.CELL_M)
  data = d
  log_('I', string.format('rivers: %d, made within %d m of the camera', #d.rivers, M.RADIUS_M))
end

function M.onClientEndMission() clear() end       -- the objects are in MissionGroup and go with the level

function M.onUpdate()
  if not data then return end
  local ok, err = pcall(step)
  if not ok then
    log_('E', 'rivers stopped: ' .. tostring(err))
    data = nil
  end
end

return M
