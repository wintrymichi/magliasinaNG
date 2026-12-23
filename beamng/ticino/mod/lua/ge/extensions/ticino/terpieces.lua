-- Ticino streaming: the drawn terrain as a grid of small TerrainBlocks (settings "terMode": "pieces"; stream.lua).
--
-- Why: each move of the one 1024 x 1024 block takes 111-206 ms in one frame, ~30 ms of Lua and the rest the engine's
-- first draw of the moved block, which grows with its area. In this mode the block of the level (M.TERRAIN, "the physics
-- block") goes on following the car as before but is not drawn, and what is drawn is a grid of pieces of M.SIZE samples,
-- at most one of them made or placed in a frame.
--
-- The grid: pieces every STEP = SIZE - OVERLAP samples, every one within R of the car's (about GRID_M of terrain on every
-- side of it). They overlap because a block of N samples has only N - 1 squares: side by side at SIZE samples there
-- would be a 1.5 m slit along every seam (BeamNG.Earth lattice.lua P1: "the 2 m strip on the N and E sides is not
-- ground"). A piece's place in the pool is its index modulo 2 R + 1: one that comes in takes the block of the one that
-- left at the other end, which is out of the grid, so no wanted piece is ever taken away. Nothing is created or deleted
-- once the pool is made.
--
-- No holes, by these rules:
--   - the far ground of a tile is hidden only while real ground is drawn over all of it (covers(); objects.lua farCover),
--     FAR_LAG frames after its last piece came, and is shown again in the frame a piece leaves it. A tile
--     the grid's rim covers only in part is drawn too, sunk by objects.FAR_SINK_M under the real ground;
--   - the physics block is drawn (as in the "window" mode) from the start until the whole grid stands, and again in any
--     frame in which a piece within NEAR_M of the car is missing (a teleport, a grid that fell behind).
--
-- What the game does with several TerrainBlocks was NOT known when this was written. Every such assumption is one
-- setting and one function of the section "what depends on the game": change it there.

local terwin = require('ticino/terwin')
local png = require('ticino/png')

local M = {}

M.SIZE = 256               -- samples a side of a piece: 128, 256 or 512 (settings "terPiece")
M.OVERLAP = 4              -- samples two neighbours share: at least 2, whole pixels of the base maps (basePx, 4)
M.GRID_M = 768             -- about this much drawn terrain on every side of the car, less HYST_M (whole pieces)
M.HYST_M = 48              -- the grid's middle changes only this far past a piece's edge
M.NEAR_M = 300             -- a piece missing this near the car: the physics block is drawn
M.FAR_LAG = 2              -- frames both the far ground (or the physics block) and a new piece are drawn
M.AHEAD_S = 2              -- the missing pieces are taken nearest first to where the car is in this many seconds
M.BUDGET_MS = 3            -- Lua a frame for a piece's files
M.BATCH = 1                -- pieces placed in the same frame: the terrain's shadows are drawn again once a frame whatever
                           -- changed (35 ms at any size, PC 2026-12-23), so 5 pieces together may cost little more than
                           -- one; they are placed sooner when nothing else is missing or a near piece is
M.JUMP_WAIT_FRAMES = 200   -- a jump holds the pause until the grid stands, at most this many frames
M.MAX_FAILS = 3            -- pieces that failed before the mode turns itself off (back to the "window" mode)

-- What depends on the game (settings {"pieces": {...}}):
M.PHYS_HIDE = 'hidden'     -- how the physics block is not drawn: 'hidden' setHidden(true): it still collides (PC
                           -- 2026-12-23, 0.41), but a be:reloadCollision() made while it is hidden gives the collision
                           -- to a drawn piece: M.reloadWith shows it for the call. 'render' setRenderEnabled(false):
                           -- the car fell through everywhere (same day), though BeamNG.Earth notes that such a
                           -- block "stays fully collidable", Linux 0.39/0.40), 'none' drawn
M.PHYS_ORDER = 'first'     -- which block the physics uses: 'first' the one that existed first, the level's own (Earth's
                           -- probes: "only the first block collides"), 'last' the newest: the level's block is made
                           -- again after the pool
M.CREATE = 'frame'         -- the pool made 'frame': one piece a frame in the first jump's pause; 'start': all of it when
                           -- the level starts, before the first frame (Earth: a second block created with a vehicle in
                           -- the world dropped the vehicle through the ground). Pieces that are already in the level
                           -- under the names pieceName() gives are used as they are in both cases
M.BASE = 'own'             -- the pieces' base colour: 'own' a map of its own extent, on copies of the terrain materials
                           -- for each place of the pool; 'flat' one plain colour a material, one set of copies for all
                           -- pieces (no colour differences of the ground, far fewer textures); 'shared' the level's
                           -- materials as they are, with the physics block's map (right only if the engine lays the
                           -- base map by the world and not from each block's corner; for tests)
M.SLOT_PX = 0              -- pixels a side of a piece's base map; 0: the level's texture set (baseTexSize, 256)
M.FIT_DETAIL = true        -- the copies' detail and macro repeats changed a little so that a whole number of them fits
                           -- a step of the grid: textures start at each block's corner, else the pattern is cut at every seam
M.TEX_SIZE = 256           -- the pieces' own baseTexSize field (0: the physics block's)
M.TERRAIN = 'theTerrain'
M.MATERIALS_FILE = '/levels/%s/art/terrains/main.materials.json'

local S = nil
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

-- ------------------------------------------------------------------ what depends on the game
local function pieceName(k) return 'ticinoTerPiece_' .. k end

-- Draw the physics block or not; it has to collide either way (PHYS_HIDE).
local function drawPhysics(tb, on)
  if M.PHYS_HIDE == 'render' and not tb.setRenderEnabled then
    log('W', 'ticino', 'no TerrainBlock:setRenderEnabled: the physics block is hidden by setHidden')
    M.PHYS_HIDE = 'hidden'
  end
  if M.PHYS_HIDE == 'render' then tb:setRenderEnabled(on)
  elseif M.PHYS_HIDE == 'hidden' then tb:setHidden(not on) end
  if M.PHYS_HIDE ~= 'none' then tb:setField('castShadows', 0, (on and S.shadows) and '1' or '0') end
end

-- The fields a piece takes from the physics block
local BLOCK_FIELDS = { 'squareSize', 'maxHeight', 'materialTextureSet', 'baseTexSize', 'lightMapSize', 'screenError' }
local function copyFields(from, to)
  for _, f in ipairs(BLOCK_FIELDS) do
    local ok, v = pcall(function() return from:getField(f, 0) end)
    if ok and v ~= nil and v ~= '' then to:setField(f, 0, v) end
  end
end

-- PHYS_ORDER 'last': the physics block deleted and made again after the pool. Returns the block to use from now on.
local function orderPhysics(tb)
  if M.PHYS_ORDER ~= 'last' then return tb end
  local p, file = tb:getPosition(), tb:getField('terrainFile', 0)
  local nb = createObject('TerrainBlock')
  copyFields(tb, nb)
  nb:setField('terrainFile', 0, file)
  nb:setPosition(vec3(p.x, p.y, p.z))
  tb:delete()
  nb:registerObject(M.TERRAIN)
  nb.canSave = false
  scenetree.MissionGroup:addObject(nb)
  log('I', 'ticino', 'physics terrain block made again after the pieces')
  return nb
end

-- One piece made (o nil) or placed again: the only place that touches a piece's TerrainBlock.
local function placeBlock(o, name, ter, x, y, z)
  if not o then
    o = createObject('TerrainBlock')
    copyFields(S.tb, o)
    if M.TEX_SIZE > 0 then o:setField('baseTexSize', 0, tostring(M.TEX_SIZE)) end
    o:setField('castShadows', 0, S.shadows and '1' or '0')
    o:setField('terrainFile', 0, ter)
    o:setPosition(vec3(x, y, z))
    o:registerObject(name)
    o.canSave = false
    S.group:addObject(o)
    return o
  end
  o:setField('maxHeight', 0, tostring(S.cfg.maxHeight))
  o:setField('castShadows', 0, S.shadows and '1' or '0')
  o:setPosition(vec3(x, y, z))
  o:setField('terrainFile', 0, ter)
  o:postApply()
  return o
end

-- ------------------------------------------------------------------ materials
-- The texture set's base slot in pixels, from the level's terrain materials (the base textures have to be that size),
-- and the terrain materials by their internal name
function M.slotPx(level)
  local text = readFile(string.format(M.MATERIALS_FILE, level))
  local ok, t = pcall(jsonDecode, text or '')
  local px, mats = 256, {}
  if ok and type(t) == 'table' then
    for _, m in pairs(t) do
      if m.class == 'TerrainMaterialTextureSet' and type(m.baseTexSize) == 'table' then
        px = tonumber(m.baseTexSize[1]) or px
      elseif m.class == 'TerrainMaterial' and m.internalName then mats[m.internalName] = m end
    end
  end
  return px, mats
end

-- A repeat of v samples changed to the nearest that fits a whole number of times in n
local function fit(v, n)
  v = tonumber(v)
  if not v or v <= 0 then return nil end
  return v >= n and n or n / floor(n / v + 0.5)
end
M._fit = fit

local NOT_COPIED = { name = true, internalName = true, class = true, persistentId = true, __parent = true }

-- A copy of terrain material `name` called name .. suffix (the level may have it already)
local function copyMaterial(name, suffix)
  local objName = 'ticinoTer_' .. name .. suffix
  local o = scenetree.findObject(objName)
  if o then return o end
  local src = S.mats[name]
  if not src then error('terrain material not in the level\'s file: ' .. name) end
  o = createObject('TerrainMaterial')
  o:setField('internalName', 0, name .. suffix)
  for f, v in pairs(src) do
    if not NOT_COPIED[f] then
      if M.FIT_DETAIL and (f:find('DetailTexSize', 1, true) or f:find('MacroTexSize', 1, true)) then
        v = fit(v, S.step) or v
      end
      if type(v) == 'table' then
        local t = {}
        for i, e in ipairs(v) do t[i] = tostring(e) end
        v = table.concat(t, ' ')
      elseif type(v) == 'boolean' then v = v and '1' or '0' end
      o:setField(f, 0, tostring(v))
    end
  end
  o:registerObject(objName)
  o.canSave = false
  S.nMats = S.nMats + 1
  S.madeMats[#S.madeMats + 1] = o:getID()
  return o
end

local function setBase(o, file)
  o:setField('baseColorBaseTex', 0, file)
  o:setField('baseColorBaseTexSize', 0, tostring(M.SIZE * (S.cfg.baseSizeUnit == 'metres' and S.cfg.square or 1)))
end

-- The plain colour of a material as a base map (BASE 'flat'), one file a colour
local function flatFile(name)
  local c = (S.cfg.baseFlat or {})[name] or { 110, 110, 100 }
  local p = S.temp .. string.format('flat_%d_%d_%d.png', c[1], c[2], c[3])
  if not S.flat[p] then
    local row, rows = string.rep(string.char(c[1], c[2], c[3]), S.px), {}
    for i = 1, S.px do rows[i] = row end
    assert(terwin.writeFile(p, png.write(rows, S.px, S.px)))
    S.flat[p] = true
  end
  return p
end

-- The name of terrain material `name` in the .ter of the piece in place k. The material (a copy) is made when the first
-- piece that needs it comes.
local function pieceMaterial(k, name)
  if M.BASE == 'shared' then return name end
  local streamed = S.layerKey[name] ~= nil
  local suffix = '__tf'                              -- one copy for all pieces
  if M.BASE == 'own' and streamed then suffix = '__p' .. k end
  local key = name .. suffix
  if not S.copies[key] then
    local o = copyMaterial(name, suffix)
    if M.BASE == 'flat' and streamed then setBase(o, flatFile(name)) end
    S.copies[key] = o
  end
  return key
end

-- ------------------------------------------------------------------ grid
-- the piece whose step (x, y) lies in: indices of STEP samples from the origin
local function pieceAt(x, y)
  local c, m = S.cfg, S.stepM
  return floor((x - c.origin[1]) / m), floor((y - c.origin[2]) / m)
end

local function placeOf(px, py) return (py % S.side) * S.side + px % S.side + 1 end

local function wanted(px, py)
  local c = S.centre
  return c and abs(px - c[1]) <= S.R and abs(py - c[2]) <= S.R
end

local function placed(px, py)
  local p = S.pool[placeOf(px, py)]
  return p and p.px == px and p.py == py and p or nil
end

-- prepared and waiting for the others of its batch
local function isReady(px, py)
  for _, j in ipairs(S.ready) do if j.px == px and j.py == py then return true end end
  return false
end

-- the missing piece to make next: the nearest to where the car will be
local function nextMissing(but)
  local c, m = S.cfg, S.stepM
  local x, y = S.x + (S.vx or 0) * M.AHEAD_S, S.y + (S.vy or 0) * M.AHEAD_S
  local best, bd
  for py = S.centre[2] - S.R, S.centre[2] + S.R do
    for px = S.centre[1] - S.R, S.centre[1] + S.R do
      if not placed(px, py) and not isReady(px, py) and not (but and but.px == px and but.py == py) then
        local dx, dy = c.origin[1] + (px + 0.5) * m - x, c.origin[2] + (py + 0.5) * m - y
        local d = dx * dx + dy * dy
        if not bd or d < bd then best, bd = { px, py }, d end
      end
    end
  end
  return best
end

local function nearMissing()
  local x0, y0 = pieceAt(S.x - M.NEAR_M, S.y - M.NEAR_M)
  local x1, y1 = pieceAt(S.x + M.NEAR_M, S.y + M.NEAR_M)
  for py = y0, y1 do
    for px = x0, x1 do if not placed(px, py) then return true end end
  end
  return false
end

-- Is far tile (tx, ty) (cfg.cell samples) wholly under drawn terrain? Second value: is a part of it?
local function covers(tx, ty)
  local c = S.cfg
  if S.physOn and S.window then
    local wx, wy, n = S.window[1] / c.cell, S.window[2] / c.cell, c.window / c.cell
    if tx >= wx and tx < wx + n and ty >= wy and ty < wy + n then return true, true end
  end
  local all, any = true, false
  for py = floor(ty * c.cell / S.step), floor(((ty + 1) * c.cell - 1) / S.step) do
    for px = floor(tx * c.cell / S.step), floor(((tx + 1) * c.cell - 1) / S.step) do
      local p = placed(px, py)
      if p then any = true end
      if not p or S.frame - p.at < M.FAR_LAG then all = false end
    end
  end
  return all, any
end

-- objects.lua asks for every far entry: the square of far tiles x0..x1, y0..y1. Returns hide it?, sink it? (a coarse
-- tile: hidden if any of it is under drawn terrain, as with the window)
local function farCover(x0, y0, x1, y1)
  local c = S.cfg
  local fine = x0 == x1 and y0 == y1
  if S.physOn and S.window and not fine then
    local wx, wy, w = S.window[1] / c.cell, S.window[2] / c.cell, c.window / c.cell
    if x0 < wx + w and wx <= x1 and y0 < wy + w and wy <= y1 then return true, false end
  end
  local g = S.centre
  if not g then return fine and (covers(x0, y0)) or false, false end
  local k = S.step / c.cell                          -- the tiles the grid reaches
  local gx0, gx1 = floor((g[1] - S.R) * k), floor((g[1] + S.R + 1) * k)
  local gy0, gy1 = floor((g[2] - S.R) * k), floor((g[2] + S.R + 1) * k)
  if fine then
    if not S.physOn and (x0 < gx0 or x0 > gx1 or y0 < gy0 or y0 > gy1) then return false, false end
    local all, any = covers(x0, y0)
    return all, any and not all
  end
  for ty = max(y0, gy0), min(y1, gy1) do
    for tx = max(x0, gx0), min(x1, gx1) do if covers(tx, ty) then return true, false end end
  end
  return false, false
end

local function setPhysics(on)
  if S.physOn == on then return end
  S.physOn = on
  drawPhysics(S.tb, on)
  S.coverDirty = true
  S.physShown = S.physShown + (on and 1 or 0)
  log('I', 'ticino', on and 'terrain pieces: the physics block is drawn (pieces missing near the car)'
    or string.format('terrain pieces: all %d placed, the physics block is no longer drawn', S.count))
end

-- ------------------------------------------------------------------ files of a piece
local function removeFiles(f)
  for _, p in pairs(f or {}) do
    if FS:fileExists(p) then pcall(function() FS:removeFile(p) end) end
  end
end

local function makeJob(px, py)
  S.serial = S.serial + 1
  local k, id = placeOf(px, py), S.serial
  local job = { px = px, py = py, k = k, files = {}, ms = 0, frames = 0 }
  job.co = coroutine.create(function(yieldFn)
    local wx, wy = px * S.step, py * S.step
    local parts = terwin.leanTerParts(terwin.yieldingCache(S.tcache, yieldFn), S.pcfg, wx, wy, function(name)
      local key = pieceMaterial(k, name)
      if S.layerKey[name] and M.BASE == 'own' then job.own = job.own or {}; job.own[#job.own + 1] = S.copies[key] end
      return key
    end, yieldFn)
    job.files.ter = S.temp .. 'p' .. id .. '.ter'
    assert(terwin.writeParts(job.files.ter, parts, yieldFn))
    if job.own then
      local rows, n = terwin.baseAt(S.tcache, S.bcache, S.pcfg, S.layerKey, wx, wy, S.px, yieldFn)
      job.files.base = S.temp .. 'pbase_' .. id .. '.png'
      assert(terwin.writeParts(job.files.base, png.parts(rows, n, n, yieldFn), yieldFn))
    end
  end)
  return job
end

-- ------------------------------------------------------------------ for stream.lua
function M.active() return S ~= nil end

-- o: cfg, level, tb (the physics block), group, clock, temp (folder), tcache, bcache, layerKey, shadows, onCover (called
-- when the tiles under drawn terrain changed). Returns the grid's farCover for objects.lua, or nil (sizes not usable).
function M.init(o)
  local cfg = o.cfg
  if not (M.SIZE == 128 or M.SIZE == 256 or M.SIZE == 512) or M.OVERLAP < 2 or M.OVERLAP % cfg.basePx ~= 0
    or M.OVERLAP > M.SIZE / 2 then
    log('E', 'ticino', string.format('terPiece %s with an overlap of %s not usable (128, 256 or 512; whole pixels of %d '
      .. 'samples): terMode window', tostring(M.SIZE), tostring(M.OVERLAP), cfg.basePx))
    return nil
  end
  S = {}
  for k, v in pairs(o) do S[k] = v end
  S.step = M.SIZE - M.OVERLAP
  S.stepM = S.step * cfg.square
  S.R = max(1, floor(M.GRID_M / S.stepM + 0.5))
  S.side = 2 * S.R + 1                               -- pieces a side
  S.count = S.side * S.side
  S.pool, S.copies, S.madeMats, S.flat, S.ready = {}, {}, {}, {}, {}
  S.frame, S.serial, S.moves, S.fails, S.nMats, S.nPlaced, S.physShown = 0, 0, 0, 0, 0, 0, 0
  S.physOn = true
  S.px, S.mats = M.slotPx(o.level)
  if M.SLOT_PX > 0 then S.px = M.SLOT_PX end
  S.pcfg = setmetatable({ window = M.SIZE }, { __index = cfg })
  log('I', 'ticino', string.format('terrain pieces: %d x %d of %d samples (one every %.0f m), at least %.0f m round the car, base %s '
    .. 'at %d px, physics block %s, hidden by %s, pool made by %s', S.side, S.side, M.SIZE, S.stepM,
    S.R * S.stepM - M.HYST_M, M.BASE, S.px, M.PHYS_ORDER, M.PHYS_HIDE, M.CREATE))
  return farCover
end

-- The car (or what the streaming follows) is at (x, y), moving (vx, vy) m/s. exact: a jump (no hysteresis).
function M.focus(x, y, vx, vy, exact)
  if not S then return end
  S.x, S.y, S.vx, S.vy = x, y, vx, vy
  local cx, cy = pieceAt(x, y)
  local c = S.centre
  if not exact and c then
    local x0, y0 = S.cfg.origin[1] + c[1] * S.stepM, S.cfg.origin[2] + c[2] * S.stepM
    if x >= x0 - M.HYST_M and x < x0 + S.stepM + M.HYST_M and y >= y0 - M.HYST_M and y < y0 + S.stepM + M.HYST_M then
      return
    end
  end
  if c and c[1] == cx and c[2] == cy then return end
  S.centre = { cx, cy }
  -- the pieces that stay in the grid keep their place; the others count as missing until they are placed again
  S.nPlaced = 0
  for _, p in pairs(S.pool) do if wanted(p.px, p.py) then S.nPlaced = S.nPlaced + 1 end end
end

function M.pending() return S ~= nil and S.centre ~= nil and S.nPlaced < S.count end
-- (at a jump the pause lasts until this is false)
function M.unsettled() return S ~= nil and S.centre ~= nil and (S.physOn or S.nPlaced < S.count) end
function M.urgent() return S ~= nil and S.nearMiss == true end

-- The physics block now stands at window (wx, wy) (samples); the swap may have turned its drawing on again.
function M.physicsMoved(wx, wy)
  if not S then return end
  S.window = { wx, wy }
  if S.centre and nearMissing() then S.nearMiss = true; S.physOn = true end
  drawPhysics(S.tb, S.physOn)
  S.coverDirty = true
end

-- be:reloadCollision (fn) gives the collision to one block that is not hidden, and with drawn pieces in the level that
-- was a piece even when the physics block was drawn too (PC 2026-12-23: the car stood on one piece and fell through
-- beside it). So the physics block is the only one shown for the call, in the middle of the frame's Lua: nothing of it
-- is drawn.
function M.reloadWith(fn)
  if not S then return fn() end
  local hide = M.PHYS_HIDE == 'hidden' and not S.physOn
  for _, p in pairs(S.pool) do p.obj:setHidden(true) end
  if hide then S.tb:setHidden(false) end
  local ok, err = pcall(fn)
  if hide then S.tb:setHidden(true) end
  for _, p in pairs(S.pool) do p.obj:setHidden(false) end
  if not ok then error(err, 0) end
end

-- Once a frame, before any step: what is drawn follows what is placed.
function M.frame()
  if not S or not S.centre then return end
  S.frame = S.frame + 1
  S.nearMiss = nearMissing()
  if S.nearMiss then setPhysics(true)
  elseif S.physOn and S.nPlaced == S.count and S.frame - (S.lastAt or 0) >= M.FAR_LAG then
    if not S.ordered then
      S.ordered = true
      S.tb = orderPhysics(S.tb)
      if S.onTerrain then S.onTerrain(S.tb) end
    end
    setPhysics(false)
  end
  if S.lagAt and S.frame - S.lagAt >= M.FAR_LAG then S.lagAt = nil; S.coverDirty = true end
  if S.coverDirty then S.coverDirty = nil; S.onCover() end
end

local function fail(err)
  S.fails = S.fails + 1
  log('E', 'ticino', 'terrain piece failed: ' .. tostring(err))
  if S.fails >= M.MAX_FAILS then
    log('E', 'ticino', 'terrain pieces off: back to the one block')
    local cb, off = S.onCover, S.onOff
    M.clear()
    if off then off() end
    cb()
  end
end

-- The files of the next missing piece, for budgetMs (nil: to the end). Returns true when a piece waits for commit().
function M.prepare(budgetMs)
  if not S then return false end
  local keep = {}
  for _, j in ipairs(S.ready) do
    if wanted(j.px, j.py) then keep[#keep + 1] = j else removeFiles(j.files) end
  end
  S.ready = keep
  local job = S.job
  if job and job.done and #S.ready < M.BATCH - 1 and not S.nearMiss and nextMissing(job) then
    S.ready[#S.ready + 1] = job
    job, S.job = nil, nil
  end
  if job and not wanted(job.px, job.py) then removeFiles(job.files); job, S.job = nil, nil end
  if not job then
    local n = nextMissing()
    if not n then return #S.ready > 0 end
    job = makeJob(n[1], n[2])
    S.job = job
  end
  if job.done then return true end           -- (its batch is full, or nothing else is missing)
  local t0 = S.clock()
  job.t0, job.budget = t0, budgetMs
  local ok, err = coroutine.resume(job.co, function()
    if job.budget and S.clock() - job.t0 > job.budget then coroutine.yield() end
  end)
  job.ms, job.frames = job.ms + S.clock() - t0, job.frames + 1
  if not ok then
    removeFiles(job.files)
    S.job = nil
    fail(err)
    return false
  end
  job.done = coroutine.status(job.co) == 'dead'
  return job.done and (#S.ready >= M.BATCH - 1 or S.nearMiss or not nextMissing(job))
end

-- One prepared piece onto its block: one TerrainBlock made or placed.
local function commitOne(job)
  local cfg, t0 = S.cfg, S.clock()
  local old = S.pool[job.k]
  local obj = old and old.obj or scenetree.findObject(pieceName(job.k)) or nil
  local created = obj == nil
  local wx, wy = job.px * S.step, job.py * S.step
  local ok, res = pcall(function()
    for _, o in ipairs(job.own or {}) do setBase(o, job.files.base) end
    return placeBlock(obj, pieceName(job.k), job.files.ter, cfg.origin[1] + wx * cfg.square,
      cfg.origin[2] + wy * cfg.square, cfg.z0)
  end)
  if not ok then
    removeFiles(job.files)
    fail(res)
    return nil
  end
  -- the files of the placement before the last (the engine may still read the last one's)
  if old then removeFiles(old.oldFiles) end
  S.pool[job.k] = { obj = res, px = job.px, py = job.py, at = S.frame, files = job.files, oldFiles = old and old.files }
  S.nPlaced, S.moves = S.nPlaced + 1, S.moves + 1
  S.lastAt, S.lagAt = S.frame, S.frame
  return { ms = S.clock() - t0, buildMs = job.ms, frames = job.frames, wx = wx, wy = wy, created = created }
end

-- The prepared pieces (BATCH) onto their blocks, all in this frame. Returns { ms, buildMs, frames, wx, wy, created, n }.
function M.commit()
  if not S then return nil end
  local jobs = S.ready
  S.ready = {}
  if S.job and S.job.done then jobs[#jobs + 1] = S.job; S.job = nil end
  local all
  for _, job in ipairs(jobs) do
    local r = S and commitOne(job)                    -- (S is nil once the mode turned itself off)
    if not S then removeFiles(job.files) end
    if r and all then
      all.ms, all.buildMs, all.frames, all.n = all.ms + r.ms, all.buildMs + r.buildMs, all.frames + r.frames, all.n + 1
      all.created = all.created or r.created
    elseif r then
      all = r
      all.n = 1
    end
  end
  -- the far ground of the tiles these pieces left is shown in this frame
  if all and S then S.onCover() end
  return all
end

-- CREATE 'start': the whole pool now, round (x, y)
function M.fill(x, y)
  M.focus(x, y, 0, 0, true)
  while S and M.pending() do
    if M.prepare(nil) then M.commit() end
  end
end

function M.clear()
  if not S then return end
  if S.job then removeFiles(S.job.files) end
  for _, j in ipairs(S.ready) do removeFiles(j.files) end
  if not S.physOn then S.physOn = true; pcall(drawPhysics, S.tb, true) end
  for _, p in pairs(S.pool) do
    pcall(function() p.obj:delete() end)
    removeFiles(p.files)
    removeFiles(p.oldFiles)
  end
  for _, id in ipairs(S.madeMats) do
    local o = scenetree.findObjectById(id)
    if o then pcall(function() o:delete() end) end
  end
  local fl = {}
  for p in pairs(S.flat) do fl[#fl + 1] = p end
  removeFiles(fl)
  S = nil
end

function M.status()
  if not S then return 'off' end
  return { size = M.SIZE, side = S.side, count = S.count, placed = S.nPlaced, moves = S.moves, fails = S.fails,
           materials = S.nMats, physicsDrawn = S.physOn, physicsShown = S.physShown, centre = S.centre }
end

-- for tests
M._covers = function(tx, ty) return S and covers(tx, ty) end
M._placed = function(px, py) return S and placed(px, py) end

return M
