-- The rivers and small lakes of the Ticino (GE extension 'ticino_rivers', modScript.lua): River and WaterBlock objects made round the
-- camera from rivers.json (region_base.write_rivers) and dropped behind it, instead of some 8,000 of them in the scene all the time: each one costs
-- occlusion queries in every frame, wherever it is (the engine has 8,192 a frame). The big lakes stay in the base scene.
--
--   rivers.json  { sets = { { class, radius, fields = what all of the set have alike, rows = { { name, nodes | position + scale, ... }, ... } }, ... } }
--
-- Console:  ticino_rivers.stats()   ticino_rivers.off()        settings/ticino.json "rivers": false makes none.

local M = {}
local pace = require('ticino/pace')      -- pace.busy: this frame changed the scene already (set by stream.lua)
local base = require('ticino/base')      -- index() and plan(): the grid and the ring of its sounds

M.LEVEL = 'ticino'
M.FILE = '/levels/ticino/rivers.json'
M.SETTINGS_FILE = '/settings/ticino.json'
M.RIVERS = true
M.HYST_M = 300             -- made when its middle is within the set's radius of the camera (a river is 600 m long at most), dropped this far beyond
M.MOVE_M = 100             -- the set is looked at again once the camera moved this far
M.CELL_M = 1000
M.WAIT_FRAMES = 30         -- a river waits for a frame without other changes of the scene, but no longer than this

local sets = nil           -- { { class, radius, fields, rows, points, grid, live = { [row] = object id } }, ... }
local liveCount = 0
local lastXY, queue, waited = nil, nil, 0     -- queue: { add = { { set, row }, ... }, drop = { ... }, ai, di }

local function log_(level, msg) if rawget(_G, 'log') then log(level, 'ticino', msg) else print(msg) end end

local function readJson(path)
  local text = FS:fileExists(path) and readFile(path)
  if not text then return nil end
  local ok, t = pcall(jsonDecode, text)
  if ok and type(t) == 'table' then return t end
  log_('W', path .. ' is not valid JSON: ignored')
end

-- the middle of a river's box, of a block
function M.middle(r)
  if not r.nodes then return { r.position[1], r.position[2] } end
  local x0, y0, x1, y1 = math.huge, math.huge, -math.huge, -math.huge
  for _, n in ipairs(r.nodes) do
    x0, x1, y0, y1 = math.min(x0, n[1]), math.max(x1, n[1]), math.min(y0, n[2]), math.max(y1, n[2])
  end
  return { (x0 + x1) / 2, (y0 + y1) / 2 }
end

-- the object as the level's items.level.json has it
function M.object(set, r)
  local o = { class = set.class, __parent = 'MissionGroup' }
  if r.nodes then o.position = { r.nodes[1][1], r.nodes[1][2], r.nodes[1][3] } end
  for k, v in pairs(set.fields) do o[k] = v end
  for k, v in pairs(r) do o[k] = v end
  return o
end

local function make(set, i)
  local r = set.rows[i]
  Sim.deserializeObjectsFromText('[' .. jsonEncode(M.object(set, r)) .. ']', true, true)
  local o = scenetree.findObject(r.name)
  if not o then error(set.class .. ' ' .. tostring(r.name) .. ' was not made') end
  o.canSave = false
  set.live[i] = o:getID()
  liveCount = liveCount + 1
end

local function drop(set, i)
  local o = scenetree.findObjectById(set.live[i])
  set.live[i] = nil
  liveCount = liveCount - 1
  if o then o:delete() end
end

-- what to make and to drop for a camera at x, y
local function plan(x, y)
  local q = { add = {}, drop = {}, ai = 1, di = 1 }
  for _, set in ipairs(sets) do
    local p = base.plan(set.points, set.grid, M.CELL_M, set.live, x, y, set.radius, M.HYST_M)
    for _, i in ipairs(p.add) do q.add[#q.add + 1] = { set, i } end
    for _, i in ipairs(p.drop) do q.drop[#q.drop + 1] = { set, i } end
  end
  return q
end

local function camXY()
  local cam = rawget(_G, 'core_camera')
  if cam and cam.getPositionXYZ then
    local ok, x, y = pcall(cam.getPositionXYZ)
    if ok and type(x) == 'number' then return x, y end
  end
end

-- one water made or dropped a frame
local function step()
  local x, y = camXY()
  if not x then return end
  if not lastXY or (x - lastXY[1]) ^ 2 + (y - lastXY[2]) ^ 2 > M.MOVE_M * M.MOVE_M then
    lastXY = { x, y }
    queue = plan(x, y)
  end
  if not queue then return end
  if pace.busy and waited < M.WAIT_FRAMES then waited = waited + 1; return end
  waited = 0
  if queue.ai <= #queue.add then
    make(queue.add[queue.ai][1], queue.add[queue.ai][2])
    queue.ai = queue.ai + 1
  elseif queue.di <= #queue.drop then
    drop(queue.drop[queue.di][1], queue.drop[queue.di][2])
    queue.di = queue.di + 1
  else
    queue = nil
  end
end

local function clear() sets, liveCount, lastXY, queue, waited = nil, 0, nil, nil, 0 end

function M.off()
  for _, set in ipairs(sets or {}) do
    for i, _ in pairs(set.live) do drop(set, i) end
  end
  clear()
end

function M.stats()
  local s = { live = liveCount, all = 0, queued = queue and (#queue.add - queue.ai + 1 + #queue.drop - queue.di + 1) or 0 }
  for _, set in ipairs(sets or {}) do s.all = s.all + #set.rows end
  if rawget(_G, 'dump') then dump(s) end
  return s
end

function M.onClientPostStartMission(levelPath)
  clear()
  if type(levelPath) ~= 'string' or not levelPath:find('/levels/' .. M.LEVEL .. '/', 1, true) then return end
  local s = readJson(M.SETTINGS_FILE) or {}
  if s.rivers == false or not M.RIVERS then return end
  local d = readJson(M.FILE)
  if not d or type(d.sets) ~= 'table' then return end
  for _, set in ipairs(d.sets) do
    set.fields, set.live, set.points = set.fields or {}, {}, {}
    for i, r in ipairs(set.rows) do set.points[i] = M.middle(r) end
    set.grid = base.index(set.points, M.CELL_M)
    log_('I', string.format('waters: %d %s, made within %d m of the camera', #set.rows, set.class, set.radius))
  end
  sets = d.sets
end

function M.onClientEndMission() clear() end       -- the objects are in MissionGroup and go with the level

function M.onUpdate()
  if not sets then return end
  local ok, err = pcall(step)
  if not ok then
    log_('E', 'rivers stopped: ' .. tostring(err))
    sets = nil
  end
end

return M
