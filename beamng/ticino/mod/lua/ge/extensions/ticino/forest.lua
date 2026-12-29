-- Ticino streaming: the forest items of the 384 m tiles (tiles/t_<cx>_<cy>.trees.json, region.py) around the car.
-- A whole region's forest is millions of items: one Forest with all of them is out of the question, so every tile
-- within RADIUS of the car's tile gets a small Forest of its own (from a pool) with its items, thinned with distance
-- (SHARE: a fixed share of the rows, the same ones every time: a move adds or removes only the difference), made and
-- removed a few hundred a frame. Only the car's tile collides (its items are of the level's own item types; the others
-- of twins with collidable 0), and a change there asks for a collision rebuild (objects.markColDirty).
-- A row: { type index into stream.json forestTypes, x, y, z, yaw (degrees, counter-clockwise from +x), scale }, and for
-- an item that leans (a verge clump or a guard rail along a slope, a rock face) two angles more, the x and y of
-- MatrixF:setFromEuler (region.py forest_turn).
-- The types of stream.json forestNear (the verge grass: drawn to 30-50 m, a third to a half of all items) are made
-- only within NEAR_RADIUS of the car's tile.
--
-- From BeamNG.Earth (c) 2026 TecnaGamer, MIT licence (github.com/TecnaGamer/BeamNG.Earth, trees.lua): a small Forest
-- per tile from a pool (one shared Forest with ~240k items made and removed slowed every tree change to ~100 ms),
-- emptied Forests never deleted (deleting one whose items were in the static collision hung the game), the twins with
-- collidable 0 (a change costs more with every colliding item), createNewItem with setFromEuler of the negated yaw.

local files = require('ticino/files')

local M = {}

M.RADIUS = 4                          -- tiles (Chebyshev) round the car's tile that get trees
M.SINGLE = 1e-6                       -- the share of the outer rings: only the trees that stand alone (gardens, avenues, the
                                      -- edge of the woods; their yaw is 1080 and more, fartrees.mark_single), the woods
                                      -- there are the joined canopy (fartrees.py). 2026-12-29: the trees away from the
                                      -- roads are the game's models since then (pipeline one_tree.py), and rings 3 and 4
                                      -- with a quarter of all their trees were 36-49 % of the live ones
M.SHARE = { [0] = 1.0, 1.0, 1.0, M.SINGLE, 0.3 * M.SINGLE }  -- share of a tile's rows shown at that distance. Was 1/1/0.6/0.35/0.2:
                                      -- ring 2 whole means no pass when a tile comes into ring 1 (the "near" frames of
                                      -- the PC flight, ~200 ms each), rings 3 and 4 alike one pass fewer on the way in;
                                      -- with HYST about 30 % fewer passes a tile crossed, ~35 % more trees live
M.HYST = 1                            -- a tile keeps its share (and its collision) until it is this many rings beyond
                                      -- the ring that share belongs to: no pass on the way out for every ring crossed
                                      -- (PC flight 2026-10-30: 141 tiles queued at 33 m/s, each pass a ~200 ms frame)
M.PER_FRAME = 4000                    -- items made or removed a frame at most (a safety cap: see ONE_FOREST)
M.ONE_FOREST = true                   -- a frame finishes the pass of ONE tile and stops: a frame that touches a Forest
                                      -- costs ~185-200 ms in the engine whatever the number of items (PC 2026-10-30:
                                      -- 250 items a frame 118 slow frames, 64 a frame 110), so fewer frames, not fewer items
M.FORESTS_PER_FRAME = 1              -- Forests (tiles) a frame may change: each changed frame may redraw the cached sun
                                      -- shadow map (static scene), so a few big batches may beat many single tiles
M.BATCH_MAX_MS = 60                   -- with FORESTS_PER_FRAME > 1: the time a frame may spend on its batch
M.BLOCK = 3                           -- tiles of a BLOCK x BLOCK square share one Forest, and a frame does the passes
                                      -- of all of them at once: a frame that touches a Forest costs ~185-230 ms whatever
                                      -- it adds (PC flight 2026-10-31: +140 items 185 ms, +1,305 228 ms), so fewer
                                      -- Forests touched, fewer such frames (emulated: 31 a tile crossed with 1, 18 with 2,
                                      -- 11 with 3). PC flight 2026-10-31: near-forest frames 63 -> 7 (2) -> 3 (3),
                                      -- frames over 100 ms 130 -> 70 -> 52, 80.5 -> 83.0 fps; a Forest of ~3,000
                                      -- items still costs ~250 ms a touch, so its size adds little.
M.PASS_MAX_MS = 15                    -- Lua ms of a frame's forest work at most (budgeted calls; 0: no cap). 30 up to
                                      -- 2026-12-23: ~4,500 items, a frame of 50-80 ms (settings "forestPassMs")
M.CHECK_EVERY = 8                     -- items between two looks at the clock (budget, ONE_FOREST off)
M.NEAR_RADIUS = 1                     -- tiles round the car's that get the types of forestNear (a tile is 384 m wide)
M.SOLID_RADIUS = 0                    -- tiles round the car's whose items collide
M.FILE = '/levels/%s/tiles/t_%d_%d.trees.json'
M.CACHE_TILES = 200                   -- (120 was under RADIUS 4 + the prefetched ring: 81 + 40)
M.WAVE_NEAR = 1                       -- rings round the car's tile whose trees come whole before any farther tree
M.WAVE_PART = 0.4                     -- share of its trees a farther tile gets in the first pass of the wave
-- Shape variants (BeamNG.Earth trees.lua SHAPE_VARIANTS, 2026-10-15 probes): a frame that adds or removes Forest items
-- costs the engine ~0.5 us for EVERY item in the level of each SHAPE it touches, whatever its Forest: the "~200 ms a
-- touch whatever it adds" of our PC flights (a pass touches nearly all 43 tree shapes, whose items add up to ~400k).
-- The engine tells shapes apart by their path, so the non-colliding items of a block use one of SHAPE_VARIANTS
-- spellings of each path ('dir/./name', 'dir/././name': the same file, a shape of its own): a pass then touches
-- about 1/SHAPE_VARIANTS of the population. A variant's first items cost one load (~12 ms) and its own copy of the
-- shape in memory. 1 = off. 4 (Earth's value, with SPLIT_ITEMS) on the PC 2026-12-21: worst frame 326 -> 188 ms,
-- frames over 100 ms 17 -> 14, same fps (imposter squares of far trees not looked for in that flight).
M.SHAPE_VARIANTS = 4
-- ... but a spelling past the first only once the shape has SPLIT_ITEMS live non-colliding items for each spelling
-- before it (BeamNG.Earth trees.lua SPLIT_ITEMS, 2026-11-13): every spelling is a first load of its own in the engine's
-- tick (10-16 ms, then up to ~30 frames of 50-400 ms Ticking there), so small populations keep one spelling and only
-- the big ones (thousands of items, where a touch costs) split. 0: every block its variant, as before.
M.SPLIT_ITEMS = 2000

-- Forests made while the level loads, for the pool: the near-forest frames of 186-196 ms (4 a flight, PC 2026-11-01,
-- 4a53bd1) came about one per new 3x3 block early in a flight, when the pool was still empty and each new block
-- created and registered a Forest in that frame. The step's timing (read, parse, new Forest, items) is in the
-- slow-frame line to tell.
-- 24 was too few (PC 2026-12-23, ticino_slow.txt: 15 frames of ~200 ms in 27 km, each `new Forest 191 ms` with an item or
-- two in it): RADIUS 4 + HYST 1 is 11 x 11 tiles, up to 5 x 5 blocks, and the blocks ahead are made before the ones
-- behind are emptied (retarget: removals after the near passes): 25 + a row or two of 5.
M.POOL_WARM = 48
-- The trees of the tiles left behind waited at the end of a queue that every tile crossed makes anew: they never went while
-- the car drove on, their blocks kept the pool's Forests, and once those were used up each new block made one in the drive
-- (PC 2026-12-27, A2 Bellinzona-Biasca at 228 km/h: 81 -> 248 tiles; from km 18.5 on 4 frames of ~200 ms in 1.2 s). So a
-- block of them goes with the near passes, the farthest first, at each queue made with more than GONE_MAX such tiles (false:
-- never); with fewer than POOL_LOW Forests in the pool two of them, right after the car's tile. And a Forest is not made in a
-- drive at all: with the pool empty a new block goes into the Forest in use with the fewest trees (POOL_SHARE).
M.GONE_MAX = 12
M.POOL_LOW = 8
M.POOL_SHARE = true

-- The verge grass (forestNear: 76 % of the items of ti_1_m2, up to 15,000 in one tile) in cells of a NEAR_SPLIT-th of a
-- tile (3: 128 m), made within NEAR_M of the camera and removed NEAR_M + NEAR_HYST_M from it, instead of in whole tiles
-- up to NEAR_RADIUS (a square of 1,152 m for something drawn to 30-50 m: three whole tiles of it at every tile change).
-- NEAR_M: the grass is drawn to ~45 m at 1440 lines and 60 degrees, ~3 times that with a long lens. 0: whole tiles, as
-- before 2026-12-23. Settings "grassCells" (true/false).
M.NEAR_SPLIT = 3
M.NEAR_M = 160
M.NEAR_HYST_M = 64
M.NEAR_PASS_MS = 10                   -- Lua ms of a frame's grass at most (while driving)
M.NEAR_MOVE_M = 8                     -- the cells are looked at again once the camera moved this far
-- The verge grass never made again to collide: its shapes hold no collision mesh, but the car's tile was removed and
-- made again whole at every tile change, grass and all. false: as before. (With NEAR_SPLIT > 0 it is so anyway.)
M.NEAR_SOFT = true
-- The Lua of a pass prepared in the frames before it (false: all of it in the pass, as before 2026-12-23). A frame that
-- changes a Forest pays a rebuild of the engine whatever it holds, so passes must get shorter, not more. What needs no
-- Forest (reading and parsing the tile, looking through its rows, the grass sorted into its cells, a matrix an item) is
-- done PREPARE_MS at a time in quiet frames: in nearPending / grassPending, asked by stream.lua in every frame that
-- comes to the forest, gate open or not, and in prefetch. The pass then only makes and removes the items, in the same
-- order. One that is not ready yet changes nothing in that frame.
-- With its items counted before, the work of a Forest is shared out evenly: ceil(items / PASS_ITEMS) passes of the same
-- size instead of full ones and a rest. PASS_ITEMS / GRASS_ITEMS are what PASS_MAX_MS 15 / NEAR_PASS_MS 10 held on the
-- PC (~4,500 items in 30 ms, 2026-12-23), so there should be no more passes than before; both caps still hold. An item
-- removed counts a third of one made: too light only means a longer pass, up to the cap; too heavy means more passes
-- (counted alike: 489 passes instead of 438 along 6 km of real tiles).
-- Measured outside the game only: tests/forest_steps.lua.
M.PREPARE = true
M.PREPARE_MS = 2                      -- under pace.lua's calm margin (2-3 ms), or the gate would wait for these frames
M.PASS_ITEMS = 2250
M.GRASS_ITEMS = 1500

local S = nil

local function newForest()
  S.nForest = S.nForest + 1
  local f = createObject('Forest')
  f.canSave = false
  f:registerObject('ticino_forest_' .. S.nForest)
  if scenetree.MissionGroup then scenetree.MissionGroup:addObject(f) end
  return f
end

function M.init(cfg, level, markDirty)
  S = { cfg = cfg, level = level, has = cfg.forestTiles or {}, typeNames = cfg.forestTypes or {}, types = {},
        rows = {}, rowOrder = {}, tiles = {}, pool = {}, nForest = 0, blocks = {}, fn = {}, pop = {}, queue = {}, qpos = 1, markDirty = markDirty,
        stats = { made = 0, removed = 0, failed = 0, missingTypes = 0 } }
  S.nearType = {}
  for _, i in ipairs(cfg.forestNear or {}) do S.nearType[i] = true; S.hasNear = true end
  S.gcells, S.gqueue, S.gpos, S.gn = {}, {}, 1, 0
  S.gprep, S.typeBy = {}, {}
  local tm = (cfg.cell or 0) * (cfg.square or 0)
  if (M.NEAR_SPLIT or 0) > 0 and S.hasNear and tm > 0 and cfg.origin then
    S.g = { k = M.NEAR_SPLIT, tm = tm, c = tm / M.NEAR_SPLIT, ox = cfg.origin[1], oy = cfg.origin[2] }
  end
  for _ = 1, M.POOL_WARM do S.pool[#S.pool + 1] = newForest():getID() end
end

-- A tile's rows ([[type, x, y, z, yaw, scale], ...]) are parsed here, a slice at a time, not by jsonDecode: one
-- decode of a 100-300 kB tile took ~170 ms of Lua in one frame (PC 2026-11-01: "near forest" frames of 185-205 ms
-- that added 7 trees). M.PARSE_MS of parsing a frame at most when budgeted; whole while paused.
M.PARSE_MS = 6
-- The rows kept as doubles (ffi) that a garbage collection does not walk, and their numbers read digit by digit. The 400
-- tiles of Bellinzona in luajit: 542 ms instead of 2,968, 82 MB kept instead of 120, a full collection 39 ms instead of
-- 57; the same numbers bit for bit (tests/parse_ahead.lua). false: the parser before 2026-12-23.
M.FAST_ROWS = true
local hasFfi, ffi = pcall(require, 'ffi')
local P10 = { [0] = 1 }
for i = 1, 15 do P10[i] = P10[i - 1] * 10 end

-- The number of txt that starts at p: its value and the place after it. Up to 15 digits are one exact integer over one
-- exact power of ten: the quotient is rounded once, as tonumber's; anything else goes to tonumber.
local function number(txt, p)
  local byte = string.byte
  local q, neg, m, digits, dec = p, false, 0, 0, -1
  local c = byte(txt, q)
  if c == 45 then neg = true; q = q + 1; c = byte(txt, q) end
  while c do
    if c >= 48 and c <= 57 then
      m = m * 10 + (c - 48)
      digits = digits + 1
      if dec >= 0 then dec = dec + 1 end
    elseif c == 46 and dec < 0 then dec = 0
    else break end
    q = q + 1
    c = byte(txt, q)
  end
  if digits == 0 or digits > 15 or c == 101 or c == 69 then
    local e = string.find(txt, '[,%]%s]', p) or #txt + 1
    return tonumber(string.sub(txt, p, e - 1)), e
  end
  if dec > 0 then m = m / P10[dec] end
  if neg then m = -m end
  return m, q
end

-- parseRows' work with FAST_ROWS: true when the text is done
local function fastRows(ps, clock, t0, budgetMs)
  local txt, rows, byte, find = ps.txt, ps.rows, string.byte, string.find
  local d, cap, n, p = rows.d, rows.cap, rows.n, ps.pos
  while true do
    local a = find(txt, '%[%s*[^%[%s]', p)              -- the bracket of a row, not the outer one
    if not a then break end
    if (n + 1) * 6 >= cap then
      local c2 = cap * 2
      local d2 = ffi.new('double[?]', c2)
      ffi.copy(d2, d, cap * 8)
      d, cap = d2, c2
      rows.d, rows.cap = d, cap
    end
    local o, k = n * 6, 0
    local q = a + 1
    while true do
      local c = byte(txt, q)
      if not c then break
      elseif c == 93 then q = q + 1 break
      elseif c == 44 or c <= 32 then q = q + 1
      else
        local v
        v, q = number(txt, q)
        k = k + 1
        if k <= 6 then d[o + k] = v or 0
        elseif k <= 8 then                    -- a leaning item's two angles: beside the flat array, few have them
          rows.lean = rows.lean or {}
          rows.lean[2 * n + k - 6] = v
        end
      end
    end
    p = q
    if k >= 4 then
      if k < 5 then d[o + 5] = 0 end
      if k < 6 then d[o + 6] = 1 end
      n = n + 1
      rows.n = n
    end
    if budgetMs and n % 64 == 0 and clock() - t0 > budgetMs then
      ps.pos = p
      return false
    end
  end
  -- to its size: a cached tile keeps no slack
  local fit = ffi.new('double[?]', n * 6 + 1)
  ffi.copy(fit, d, (n * 6 + 1) * 8)
  rows.d, rows.cap = fit, n * 6 + 1
  return true
end
local function remember(key, r)
  S.rows[key] = r
  S.rowOrder[#S.rowOrder + 1] = key
  local at = 1                    -- the oldest go; a tile still made keeps its place (out of the order its rows stayed for good)
  while #S.rowOrder > M.CACHE_TILES and at < #S.rowOrder do
    if S.tiles[S.rowOrder[at]] then at = at + 1 else S.rows[table.remove(S.rowOrder, at)] = nil end
  end
end

-- Parse tile key's rows for at most budgetMs (nil: all); returns the rows when done, nil while not.
local function parseRows(key, clock, budgetMs)
  local r = S.rows[key]
  if r ~= nil then return r or nil end
  local ps = S.parsing
  if not ps or ps.key ~= key then
    local cx, cy = key:match('^(%-?%d+)_(%-?%d+)$')
    local t0 = clock and clock()
    local txt = readFile(files.map(string.format(M.FILE, S.level, tonumber(cx), tonumber(cy))))
    if type(txt) ~= 'string' then remember(key, false); return nil end
    ps = { key = key, txt = txt, pos = 1, rows = { n = 0 }, ms = t0 and (clock() - t0) or 0 }
    if M.FAST_ROWS and hasFfi then              -- room for rows of 24 characters: it seldom has to grow
      ps.rows.cap = 6 * (math.floor(#txt / 24) + 16)
      ps.rows.d = ffi.new('double[?]', ps.rows.cap)
    end
    S.parsing = ps
  end
  if ps.rows.d then
    local t0 = clock and clock()
    if not fastRows(ps, clock, t0, budgetMs) then
      ps.ms = ps.ms + clock() - t0
      return nil
    end
    S.parsing = nil
    S.stats.parsed = (S.stats.parsed or 0) + 1
    S.stats.parseMs = (S.stats.parseMs or 0) + ps.ms + (t0 and clock() - t0 or 0)
    remember(key, ps.rows)
    return ps.rows
  end
  local txt, rows, find, sub, tonum = ps.txt, ps.rows, string.find, string.sub, tonumber
  local t0 = clock and clock()
  -- the rows go into ONE flat array (row i at (i - 1) * 6 + 1..6, yaw 0 and scale 1 when missing), rows.n of them:
  -- a table a row kept ~600k small tables alive in the cache (200 tiles), and the collector walks every live table
  -- in each cycle (PC flights of 00e48dc: LuaGC up to 336 ms in a frame)
  local p, n = ps.pos, rows.n
  while true do
    local a, b = find(txt, '%[[^%[%]]*%]', p)
    if not a then break end
    local o, k = n * 6, 0
    local q = a + 1
    while q < b and k < 8 do
      local c = find(txt, ',', q, true)
      if not c or c > b then c = b end
      k = k + 1
      local v = tonum(sub(txt, q, c - 1))
      if k <= 6 then
        rows[o + k] = v
      else                                  -- a leaning item's two angles: beside the flat array, few have them
        rows.lean = rows.lean or {}
        rows.lean[2 * n + k - 6] = v
      end
      q = c + 1
    end
    if k < 5 then rows[o + 5] = 0 end
    if k < 6 then rows[o + 6] = 1 end
    n = n + 1
    rows.n = n
    p = b + 1
    if budgetMs and n % 64 == 0 and clock() - t0 > budgetMs then
      ps.pos = p
      ps.ms = ps.ms + clock() - t0
      return nil
    end
  end
  S.parsing = nil
  S.stats.parsed = (S.stats.parsed or 0) + 1
  S.stats.parseMs = (S.stats.parseMs or 0) + ps.ms + (t0 and clock() - t0 or 0)
  remember(key, rows)
  return rows
end
M.parseRows = function(key, clock, budgetMs) return S and parseRows(key, clock, budgetMs) end

-- 'dir/name.dae' spelled 'dir/./name.dae' (v = 1), 'dir/././name.dae' (v = 2), ...
local function variantPath(p, v)
  if v <= 0 or type(p) ~= 'string' then return p end
  local dir, name = p:match('^(.*)/([^/]+)$')
  if not dir then return p end
  return dir .. string.rep('/.', v) .. '/' .. name
end

-- the variant of a tile's (block's) non-colliding items: fixed by its block key
local function variantOf(key)
  local V = M.SHAPE_VARIANTS or 1
  if V <= 1 then return 0 end
  local tx, ty = key:match('^(%-?%d+)_(%-?%d+)$')
  tx, ty = tonumber(tx), tonumber(ty)
  if M.BLOCK > 1 then tx, ty = math.floor(tx / M.BLOCK), math.floor(ty / M.BLOCK) end
  return (tx * 7 + ty * 13) % V            -- neighbouring blocks differ
end

-- the item type of index i, solid (the level's own) or not (a twin with collidable 0; variant v > 0: its shape path
-- spelled another way, SHAPE_VARIANTS)
local function itemType(i, solid, v)
  v = (not solid and v) or 0
  local key = i .. (solid and 's' or 'n') .. (v > 0 and v or '')
  local d = S.types[key]
  if d ~= nil then return d or nil end
  local name = S.typeNames[i + 1]
  local base = name and scenetree.findObject(name)
  if not base then
    S.types[key] = false
    S.stats.missingTypes = S.stats.missingTypes + 1
    log('W', 'ticino', 'forest item type not found: ' .. tostring(name))
    return nil
  end
  if solid then
    S.types[key] = base
    return base
  end
  local twin = name .. '_tcn' .. (v > 0 and ('_v' .. v) or '')
  d = scenetree.findObject(twin)
  if not d then
    d = (worldEditorCppApi and worldEditorCppApi.createObject) and worldEditorCppApi.createObject('TSForestItemData')
      or createObject('TSForestItemData')
    if d then
      for _, f in ipairs({ 'shapeFile', 'radius', 'mass', 'rigidity', 'tightnessCoefficient', 'dampingCoefficient',
                           'windScale', 'trunkBendScale', 'branchAmp', 'detailAmp', 'detailFreq', 'annotation' }) do
        local val = base:getField(f, 0)
        if f == 'shapeFile' then val = variantPath(val, v) end
        if val and val ~= '' then d:setField(f, 0, val) end
      end
      d:setField('collidable', 0, '0')
      d:registerObject(twin)
      if Sim and Sim.getDataBlockSet then Sim.getDataBlockSet():addObject(d) end
    end
  end
  S.types[key] = d or false
  return d
end

local function blockOf(key)
  if M.BLOCK <= 1 then return nil end
  local tx, ty = key:match('^(%-?%d+)_(%-?%d+)$')
  return math.floor(tonumber(tx) / M.BLOCK) .. '_' .. math.floor(tonumber(ty) / M.BLOCK)
end

-- Block b has a tile less: an empty Forest goes back to the pool, with every block that shares it
local function leaveBlock(b)
  b.tiles = b.tiles - 1
  if b.tiles > 0 then return end
  S.pool[#S.pool + 1] = b.id
  for k, o in pairs(S.blocks) do if o == b then S.blocks[k] = nil end end
end

-- The Forest a new block shares: the one with the fewest trees, once the pool made at the start is used up (else nil)
local function sharedBlock()
  if not M.POOL_SHARE or M.BLOCK <= 1 or #S.pool > 0 or M.POOL_WARM <= 0 or S.nForest < M.POOL_WARM then return nil end
  local best, n
  for _, b in pairs(S.blocks) do
    local m = S.fn[b.id] or 0
    if b.tiles > 0 and (not best or m < n or (m == n and b.id < best.id)) then best, n = b, m end
  end
  if best then S.stats.shared = (S.stats.shared or 0) + 1 end
  return best
end

-- a Forest of the pool, or a new one
local function takeForest()
  local f
  while not f and #S.pool > 0 do f = scenetree.findObjectById(table.remove(S.pool)) end
  if not f then
    local clk = S.clk or function() return os.clock() * 1000 end
    local t0 = clk()
    f = newForest()
    S.stats.newForests = (S.stats.newForests or 0) + 1
    if S.tm then S.tm.new = S.tm.new + clk() - t0 end
  end
  return f
end

local function forestOf(t, key)
  local bk = not t.forestId and blockOf(key)
  local b = bk and (S.blocks[bk] or sharedBlock())
  if b then S.blocks[bk] = b; t.forestId, t.block = b.id, bk; b.tiles = b.tiles + 1 end
  local f = t.forestId and scenetree.findObjectById(t.forestId)
  f = f or takeForest()
  t.forestId = f:getID()
  if bk and not b then S.blocks[bk] = { id = t.forestId, tiles = 1 }; t.block = bk end
  return f
end

-- a row is shown at share s when its fixed fraction (golden ratio of its index) is under s
-- (share SINGLE: the trees that stand alone, by their yaw; under it a part of them)
local function shown(i, s, yaw)
  if s >= 1 then return true end
  if s <= M.SINGLE then
    if s <= 0 or (yaw or 0) < 1000 then return false end
    s = s / M.SINGLE                    -- (of the lone ones, the same way)
    if s >= 1 then return true end
  end
  local v = i * 0.6180339887
  return v - math.floor(v) < s
end

local function dist(key, c)
  local tx, ty = key:match('^(%-?%d+)_(%-?%d+)$')
  return math.max(math.abs(tonumber(tx) - c[1]), math.abs(tonumber(ty) - c[2]))
end

-- The blocks left behind that go with the near passes (GONE_MAX). passes: { key, share, solid, class, distance }, a block's
-- removals next to each other; the ones moved get [6].
local function goneFirst(passes)
  local groups, n, last = {}, 0, nil
  for _, p in ipairs(passes) do
    local bk = blockOf(p[1]) or p[1]
    if p[4] == 2 and p[2] == 0 then
      if bk ~= last then groups[#groups + 1] = { far = 0 } end
      local g = groups[#groups]
      g[#g + 1], g.far, n = p, math.max(g.far, p[5]), n + 1
      last = bk
    else
      last = nil
    end
  end
  if not M.GONE_MAX or n <= M.GONE_MAX then return passes end
  table.sort(groups, function(a, b)
    if a.far ~= b.far then return a.far > b.far end
    return a[1][1] < b[1][1]
  end)
  local low = #S.pool < M.POOL_LOW
  for i = 1, math.min(low and 2 or 1, #groups) do
    for _, p in ipairs(groups[i]) do p[6] = true end
  end
  local out, put = {}, false
  local function gone()
    put = true
    for _, g in ipairs(groups) do for _, p in ipairs(g) do if p[6] then out[#out + 1] = p end end end
  end
  for _, p in ipairs(passes) do
    if not put and (p[4] > 0 or (low and p[5] > 0)) then gone() end
    if not p[6] then out[#out + 1] = p end
  end
  if not put then gone() end
  return out
end

-- The car is in tile (cx, cy): a pass is queued for every tile whose share or solidity is to change (the queue of
-- the last move is dropped: a pass compares each row with what is made, so a half-done one leaves nothing wrong).
function M.retarget(cx, cy)
  if not S then return 0 end
  local c = { cx, cy }
  local want = {}
  for ty = cy - M.RADIUS, cy + M.RADIUS do
    for tx = cx - M.RADIUS, cx + M.RADIUS do
      local key = tx .. '_' .. ty
      if S.has[key] and files.near(key) then
        local d = math.max(math.abs(tx - cx), math.abs(ty - cy))
        want[key] = { share = M.SHARE[d] or 0, solid = d <= M.SOLID_RADIUS,
                      near = not S.hasNear or (not S.g and d <= M.NEAR_RADIUS) }
      end
    end
  end
  for key in pairs(S.tiles) do
    if not want[key] then want[key] = { share = 0, solid = false, near = not S.hasNear } end
  end
  local keys = {}
  -- hysteresis: a tile already at a share it would have HYST rings closer keeps it (and its collision while within
  -- SOLID_RADIUS + HYST); only a higher share, a tile that must collide now, or one beyond that is passed again
  for key, w in pairs(want) do
    local t = S.tiles[key]
    if t and not t.dirty and M.HYST > 0 then
      local d = dist(key, c)
      local keep = M.SHARE[math.max(0, d - M.HYST)] or 0
      if w.share < t.share and t.share <= keep then w.share = t.share end
      if t.solid and not w.solid and d <= M.SOLID_RADIUS + M.HYST then w.solid = true end
      if t.near and not w.near and d <= M.NEAR_RADIUS + M.HYST then w.near = true end
    end
  end
  for key, w in pairs(want) do
    local t = S.tiles[key]
    if t then
      if t.dirty or t.share ~= w.share or ((t.solid ~= w.solid or t.near ~= w.near) and w.share > 0) then keys[#keys + 1] = key end
    elseif w.share > 0 then
      keys[#keys + 1] = key
    end
  end
  -- the wave (michi, 2026-10-29): the tiles up to WAVE_NEAR rings from the car get their whole share first, the
  -- farther ones then WAVE_PART of it ring by ring, then the removals and thinnings, then the rest of the far shares
  -- (a pass adds only the rows its share has over the last one: shown() is the same rows at a higher share)
  local passes = {}
  for _, key in ipairs(keys) do
    local w, t = want[key], S.tiles[key]
    local d = dist(key, c)
    local cur = t and t.share or 0
    if d <= M.WAVE_NEAR then
      passes[#passes + 1] = { key, w.share, w.solid, 0, d }
    elseif w.share <= cur then
      passes[#passes + 1] = { key, w.share, w.solid, 2, d }
    elseif M.ONE_FOREST then          -- one pass a tile: each pass is a frame that touches its Forest
      passes[#passes + 1] = { key, w.share, w.solid, 1, d }
    elseif w.share * M.WAVE_PART <= cur then
      passes[#passes + 1] = { key, w.share, w.solid, 3, d }
    else
      passes[#passes + 1] = { key, w.share * M.WAVE_PART, w.solid, 1, d }
      passes[#passes + 1] = { key, w.share, w.solid, 3, d }
    end
  end
  table.sort(passes, function(a, b)
    if a[4] ~= b[4] then return a[4] < b[4] end
    if a[5] ~= b[5] then return a[5] < b[5] end
    return a[1] < b[1]
  end)
  if M.BLOCK > 1 then             -- the passes of one block's tiles next to each other (same class): one frame for them
    local out, done = {}, {}
    for i, p in ipairs(passes) do
      if not done[i] then
        local bk = blockOf(p[1])
        for j = i, #passes do
          local o = passes[j]
          if not done[j] and o[4] == p[4] and blockOf(o[1]) == bk then out[#out + 1] = o; done[j] = true end
        end
      end
    end
    passes = out
  end
  passes = goneFirst(passes)
  local planned = {}              -- PREPARE: the plans of the last queue, half done or not started
  for i = S.qpos, #S.queue do
    local o = S.queue[i]
    if o.plan then planned[o.key] = o end
  end
  S.queue, S.qpos, S.aheadX = {}, 1, nil
  for _, p in ipairs(passes) do
    local op = { key = p[1], share = p[2], solid = p[3], pos = 1, near = p[4] == 0 or p[6] == true, nearTypes = want[p[1]].near }
    local o = planned[op.key]     -- the same pass asked again: its plan goes on (only its own pass changes a tile)
    if o and o.share == op.share and o.solid == op.solid and o.nearTypes == op.nearTypes then op.plan = o.plan end
    S.queue[#S.queue + 1] = op
  end
  return #S.queue
end

-- a type whose items never collide (NEAR_SOFT)
local function soft(ti) return M.NEAR_SOFT and S.nearType[ti] or false end

-- Row i of a tile made in the Forest whose data fd() gives (the item, or nil); v: the variant of its shape
local function make(fd, rows, vals, i, solid, key, clock)
  local o = (i - 1) * 6
  local ti = vals[o + 1]
  local v = variantOf(key)
  if v > 0 and (M.SPLIT_ITEMS or 0) > 0 then v = math.min(v, math.floor((S.pop[ti] or 0) / M.SPLIT_ITEMS)) end
  local d = itemType(ti, solid, v)
  if not d then return nil end
  fd = fd()
  local m = MatrixF(true)
  local lean = rows.lean
  m:setFromEuler(vec3(math.rad(lean and lean[2 * i - 1] or 0), math.rad(lean and lean[2 * i] or 0),
                      -math.rad(vals[o + 5])))
  m:setPosition(vec3(vals[o + 2], vals[o + 3], vals[o + 4]))
  local tc = clock()
  local ok, made = pcall(function() return fd:createNewItem(d, m, vals[o + 6]) end)
  tc = clock() - tc
  if tc > S.tm.slowest then S.tm.slowest = tc end
  if not (ok and made) then
    S.stats.failed = S.stats.failed + 1
    return nil
  end
  if not solid then S.pop[ti] = (S.pop[ti] or 0) + 1 end
  S.stats.made = S.stats.made + 1
  return made
end

-- ---- PREPARE: a pass in two halves
-- (ahead of its pass only a tile's one pass can be planned: without ONE_FOREST a tile may have two in the queue)
local function prepares() return M.PREPARE and M.ONE_FOREST end

local LOAD = { 1, 3, 4 }          -- of an entry to remove, to make, to do both (PASS_ITEMS)

local function createItem(fd, d, m, s) return fd:createNewItem(d, m, s) end
local function removeItem(fd, it) fd:removeItem(it) end

local function matrixOf(rows, vals, i)
  local o, lean, rad = (i - 1) * 6, rows.lean, math.rad
  local m = MatrixF(true)
  m:setFromEuler(vec3(rad(lean and lean[2 * i - 1] or 0), rad(lean and lean[2 * i] or 0), -rad(vals[o + 5])))
  m:setPosition(vec3(vals[o + 2], vals[o + 3], vals[o + 4]))
  return m
end

-- make() with the matrix at hand (m; nil: made here), the tile's variant (tv) worked out once, no closure and no
-- string an item. The spelling is chosen here, not before: it follows the live items, which other passes change.
local function makeReady(fd, rows, vals, i, solid, tv, m)
  local ti, v = vals[(i - 1) * 6 + 1], tv
  if v > 0 and (M.SPLIT_ITEMS or 0) > 0 then v = math.min(v, math.floor((S.pop[ti] or 0) / M.SPLIT_ITEMS)) end
  if solid then v = 0 end
  local k = (ti * 64 + v) * 2 + (solid and 1 or 0)
  local d = S.typeBy[k]
  if d == nil then
    d = itemType(ti, solid, v) or false
    S.typeBy[k] = d
  end
  if not d then return nil end
  local ok, made = pcall(createItem, fd(), d, m or matrixOf(rows, vals, i), vals[(i - 1) * 6 + 6])
  if not (ok and made) then
    S.stats.failed = S.stats.failed + 1
    return nil
  end
  if not solid then S.pop[ti] = (S.pop[ti] or 0) + 1 end
  S.stats.made = S.stats.made + 1
  return made
end

-- The rows of a pass that change, in order: plan.e[1..n] = row * 4 + 1 (to remove) + 2 (to make); plan.m: the matrices,
-- plan.load: what is still to do, 3 an item to make and 1 to remove.
-- untilMs: the clock's time to stop at (nil: never). True when the plan is whole.
local function planOp(op, clock, untilMs)
  local p = op.plan
  if p and p.done then return true end
  if not p then
    local rows = S.rows[op.key]
    if rows == nil then
      rows = parseRows(op.key, clock, untilMs and math.max(0.5, untilMs - clock()) or nil)
      if rows == nil and S.rows[op.key] == nil then return false end
    end
    rows = rows or { n = 0 }
    p = { rows = rows, vals = rows.d or rows, row = 1, e = {}, n = 0, at = 1, m = {}, mat = 0, load = 0 }
    op.plan = p
  end
  local t = S.tiles[op.key]
  local items, itemSolid = t and t.items or {}, t and t.itemSolid or {}
  local vals, near, e, n, share = p.vals, S.nearType, p.e, p.n, op.share
  for i = p.row, p.rows.n do
    local ti = vals[(i - 1) * 6 + 1]
    local want = shown(i, share, vals[(i - 1) * 6 + 5]) and (op.nearTypes or not near[ti])
    local it = items[i]
    local c = 0
    if it and (not want or itemSolid[i] ~= (op.solid and not soft(ti))) then c, it = 1, nil end
    if want and not it then c = c + 2 end
    if c > 0 then
      n = n + 1
      e[n] = i * 4 + c
      p.load = p.load + LOAD[c]
    end
    if untilMs and i % 256 == 0 and clock() > untilMs then
      p.row, p.n = i + 1, n
      return false
    end
  end
  p.n, p.done = n, true
  return true
end

-- The passes from place j of the queue on that go to one Forest: the last one's place
local function groupEnd(j)
  local q = S.queue
  local bk = blockOf(q[j].key)
  while bk and q[j + 1] and blockOf(q[j + 1].key) == bk do j = j + 1 end
  return j
end

-- How much of load n this pass takes: an even share of the passes of at most `most` items made that n needs
local function evenShare(n, most) return math.ceil(n / math.max(1, math.ceil(n / (3 * most)))) end

-- Plan the passes of the Forest at place from of the queue and make the matrices of its next pass, until untilMs.
-- Returns the load of that pass once it is ready (0: nothing to change), nil while not; then the place of the next
-- Forest, nil when this one needs more passes.
local function prepareTrees(clock, untilMs, from)
  local q, last, n = S.queue, groupEnd(from), 0
  for j = from, last do
    if not planOp(q[j], clock, untilMs) then return nil end
    n = n + q[j].plan.load
  end
  local quota = evenShare(n, M.PASS_ITEMS)
  local left = quota
  for j = from, last do
    local p = q[j].plan
    for k = p.at, p.n do
      if left <= 0 then break end
      local c = p.e[k]
      left = left - LOAD[c % 4]
      if k > p.mat then
        if c % 4 >= 2 then p.m[k] = matrixOf(p.rows, p.vals, math.floor(c / 4)) end
        p.mat = k
        if k % 32 == 0 and clock() > untilMs then return nil end
      end
    end
    if left <= 0 then break end
  end
  return quota, quota == n and last + 1 or nil
end

-- A tile's pass is over: an empty tile gives its place in the Forest back
local function release(t, key)
  if t.n > 0 then return end
  local b = t.block and S.blocks[t.block]
  if b then
    leaveBlock(b)
  elseif t.forestId then
    S.pool[#S.pool + 1] = t.forestId
  end
  S.tiles[key] = nil
end

-- When this frame's forest work began, and the time its preparing may go on to: nearPending / grassPending have just
-- spent PREPARE_MS when the gate was open in the frame that asked them
local function passStart(clock)
  local now = clock()
  if S.prepTo and now - S.prepTo < 1 then return S.prepFrom, S.prepFrom + M.PREPARE_MS end
  return now, now + M.PREPARE_MS
end

-- M.step with PREPARE. passCap nil (paused, or no cap): planned and made here, whole.
local function stepPrepared(clock, budgetMs, burstMs, passCap, left)
  local t0, prepTo = passStart(clock)
  S.tm, S.clk = { parse = 0, new = 0, slowest = 0 }, clock
  local q, touchedAny = S.queue, false
  while S.qpos <= #q do
    local last, quota = groupEnd(S.qpos), math.huge
    if passCap then
      quota = prepareTrees(clock, prepTo, S.qpos)
      if not quota then return false end
    end
    local fid
    while S.qpos <= last do
      local op = q[S.qpos]
      planOp(op, clock)
      local p, t = op.plan, S.tiles[op.key]
      if fid and p.at <= p.n and (quota <= 0 or left <= 0) then      -- the rest of the Forest in its next pass
        S.stats.touched = (S.stats.touched or 0) + 1
        return false
      end
      if not t then
        t = { share = 0, solid = op.solid, near = op.nearTypes, items = {}, itemSolid = {}, n = 0 }
        S.tiles[op.key] = t
      end
      if not p.begun then
        p.begun, t.dirty = true, true
        if (t.solid or op.solid) and S.markDirty then S.markDirty() end
      end
      local fd
      local function data()
        fd = fd or forestOf(t, op.key):getData()
        return fd
      end
      local rows, vals, e, mats, tv, k, tc = p.rows, p.vals, p.e, p.m, variantOf(op.key), p.at, clock()
      local stop = false
      while k <= p.n do
        if left <= 0 or quota <= 0 then stop = true break end
        local c = e[k]
        local i = math.floor(c / 4)
        c = c - i * 4
        local ti = vals[(i - 1) * 6 + 1]
        if c % 2 == 1 then
          pcall(removeItem, data(), t.items[i])
          if not t.itemSolid[i] and S.pop[ti] then S.pop[ti] = S.pop[ti] - 1 end
          t.items[i], t.n = nil, t.n - 1
          S.fn[t.forestId] = (S.fn[t.forestId] or 1) - 1
          S.stats.removed = S.stats.removed + 1
          left, quota, p.load = left - 1, quota - 1, p.load - 1
        end
        if c >= 2 then
          local solid = op.solid and not soft(ti)
          local made = makeReady(data, rows, vals, i, solid, tv, mats[k])
          mats[k] = nil
          if made then
            t.items[i], t.n = made, t.n + 1
            S.fn[t.forestId] = (S.fn[t.forestId] or 0) + 1
            t.itemSolid[i] = solid
          end
          left, quota, p.load = left - 1, quota - 3, p.load - 3
        end
        k = k + 1
        if k % M.CHECK_EVERY == 0 then
          local now = clock()
          if now - tc > S.tm.slowest then S.tm.slowest = now - tc end   -- (of CHECK_EVERY items)
          tc = now
          if passCap and now - t0 > passCap then stop = k <= p.n break end
        end
      end
      p.at = k
      if fd then
        fid, touchedAny = t.forestId, true
        S.stats.lastKey = string.format('%s, %d in its Forest; step %.0f ms: prepared, new Forest %.0f, '
          .. 'slowest %d items %.1f', op.key, S.fn[fid] or 0, clock() - t0, S.tm.new, M.CHECK_EVERY, S.tm.slowest)
      end
      if stop then
        if fid then S.stats.touched = (S.stats.touched or 0) + 1 end
        return false
      end
      t.share, t.solid, t.near, t.dirty = op.share, op.solid, op.nearTypes, nil
      release(t, op.key)
      S.qpos = S.qpos + 1
      if passCap and clock() - t0 > passCap then break end
    end
    if fid then S.stats.touched = (S.stats.touched or 0) + 1 end
    if fid and budgetMs and budgetMs < 1000 then break end        -- one Forest a frame
    local limit = burstMs or budgetMs
    if limit and clock() - t0 > limit then break end
  end
  return S.qpos > #q
end

-- PREPARE: the next pass of the trees made ready in a frame without one, for at most ms. True when it had work. Past
-- the near rings a burst goes on to the next Forests while it has time: those too, up to half a pass of items.
local function prepareAhead(ms)
  local clock = S.clk
  if not clock or not prepares() or M.PASS_MAX_MS <= 0 or S.qpos > #S.queue then return false end
  local op = S.queue[S.qpos]
  if op.plan and op.readyAt == op.plan.at then return false end
  local t0 = clock()
  local at, n, quota = S.qpos, 0, nil
  repeat
    quota, at = prepareTrees(clock, t0 + ms, at)
    n = n + (quota or 0)
  until not at or op.near or at > #S.queue or n >= 3 * M.PASS_ITEMS / 2
  if quota then op.readyAt = op.plan.at end
  S.prepFrom, S.prepTo = t0, clock()
  return true
end

-- Work on the queue: at most perFrame items made or removed (nil: PER_FRAME) and budgetMs (nil: no limit).
function M.step(clock, budgetMs, perFrame, burstMs)
  if not S then return true end
  local t0 = clock()
  local passCap = M.PASS_MAX_MS > 0 and ((budgetMs and budgetMs < 1000) or burstMs) and M.PASS_MAX_MS or nil
  local left = perFrame or M.PER_FRAME
  if prepares() then return stepPrepared(clock, budgetMs, burstMs, passCap, left) end
  local q = S.queue
  local forests, ids = 0, {}
  S.tm, S.clk = { parse = 0, new = 0, slowest = 0 }, clock
  while S.qpos <= #q do
    local op = q[S.qpos]
    local t = S.tiles[op.key]
    if not t then
      t = { share = 0, solid = op.solid, near = op.nearTypes, items = {}, itemSolid = {}, n = 0 }
      S.tiles[op.key] = t
    end
    local rows = S.rows[op.key]
    if rows == nil then
      -- the tile's rows not parsed yet: parse them for at most PARSE_MS (whole when unbudgeted, i.e. paused), and if
      -- they are not done, this frame does nothing more
      local cap = (passCap or (budgetMs and budgetMs < 1000)) and M.PARSE_MS or nil
      if cap and clock() - t0 > 1 then return false end   -- a pass already ran in this frame: parse in the next
      local tp = clock()
      rows = parseRows(op.key, clock, cap)
      S.tm.parse = S.tm.parse + clock() - tp
      if rows == nil and S.rows[op.key] == nil then return false end
    end
    rows = rows or { n = 0 }
    local nrows = rows.n
    local vals = rows.d or rows       -- (the same places in both: FAST_ROWS)
    if op.pos == 1 then
      t.dirty = true
      if (t.solid or op.solid) and S.markDirty then S.markDirty() end
    end
    local fd
    local function data()
      fd = fd or forestOf(t, op.key):getData()
      return fd
    end
    local i = op.pos
    while i <= nrows and left > 0 do
      local want = shown(i, op.share, vals[(i - 1) * 6 + 5])
      if want and not op.nearTypes and S.nearType[vals[(i - 1) * 6 + 1]] then want = false end
      local it = t.items[i]
      if it and (not want or t.itemSolid[i] ~= (op.solid and not soft(vals[(i - 1) * 6 + 1]))) then
        fd = fd or forestOf(t, op.key):getData()
        pcall(function() fd:removeItem(it) end)
        if not t.itemSolid[i] then
          local ti = vals[(i - 1) * 6 + 1]
          if ti and S.pop[ti] then S.pop[ti] = S.pop[ti] - 1 end
        end
        t.items[i], t.n = nil, t.n - 1
        S.fn[t.forestId] = (S.fn[t.forestId] or 1) - 1
        S.stats.removed = S.stats.removed + 1
        left = left - 1
        it = nil
      end
      if want and not it then
        local solid = op.solid and not soft(vals[(i - 1) * 6 + 1])
        local made = make(data, rows, vals, i, solid, op.key, clock)
        if made then
          t.items[i], t.n = made, t.n + 1
          S.fn[t.forestId] = (S.fn[t.forestId] or 0) + 1
          t.itemSolid = t.itemSolid or {}
          t.itemSolid[i] = solid
        end
        left = left - 1
      end
      i = i + 1
      if budgetMs and not M.ONE_FOREST and i % M.CHECK_EVERY == 0 and clock() - t0 > budgetMs then break end
      -- a pass split over frames when the Lua of one frame passes PASS_MAX_MS (createNewItem ~70 us a tree: a whole
      -- near tile of 2,400-4,000 trees was 195-270 ms of streamer Lua in one frame, PC 2026-11-01); not while paused
      if passCap and i % M.CHECK_EVERY == 0 and clock() - t0 > passCap then break end
    end
    op.pos = i
    if i <= nrows then return false end
    local touched = fd ~= nil
    t.share, t.solid, t.near, t.dirty = op.share, op.solid, op.nearTypes, nil
    local fid = t.forestId
    release(t, op.key)
    S.qpos = S.qpos + 1
    if touched and not ids[fid] then
      ids[fid] = true
      forests = forests + 1
      S.stats.touched = (S.stats.touched or 0) + 1
    end
    if touched then
      S.stats.lastKey = string.format('%s, %d in its Forest; step %.0f ms: parse %.0f, new Forest %.0f, slowest item %.1f',
        op.key, S.fn[fid] or 0, clock() - t0, S.tm.parse, S.tm.new, S.tm.slowest)
    end
    -- the next pass in the queue on the same Forest (a block) goes in this frame too: it costs the frame little more
    local nx = q[S.qpos]
    local same = nx and fid and S.tiles[nx.key] and S.tiles[nx.key].forestId == fid
    if not same and nx and fid and M.BLOCK > 1 and not (S.tiles[nx.key] and S.tiles[nx.key].forestId) then
      local b = S.blocks[blockOf(nx.key) or '']
      same = b and b.id == fid
    end
    if M.ONE_FOREST and touched and not same and budgetMs and budgetMs < 1000 and forests >= M.FORESTS_PER_FRAME then break end
    if same and passCap and clock() - t0 > passCap then break end   -- the rest of the block in the next frame
    if same then
      -- (no time limit between the passes of one block: a second frame on the same Forest costs as much again)
    elseif burstMs then
      if clock() - t0 > burstMs then break end
    else
      local limit = (M.FORESTS_PER_FRAME > 1 and budgetMs and budgetMs < 1000) and M.BATCH_MAX_MS or budgetMs
      if limit and clock() - t0 > limit then break end
    end
  end
  return S.qpos > #q
end

function M.pending() return S and S.qpos <= #S.queue end

-- ---- The verge grass in cells (NEAR_SPLIT)
-- the grass rows of a tile by its cells: { [cell of the tile 0..k*k-1] = { row, row, ... } }; with untilMs (PREPARE)
-- nil when the clock got there first: the next call goes on
local function grassOf(key, rows, clock, untilMs)
  if rows.grass then return rows.grass end
  local g, vals, near = S.g, rows.d or rows, S.nearType
  local tx, ty = key:match('^(%-?%d+)_(%-?%d+)$')
  local x0, y0 = g.ox + tonumber(tx) * g.tm, g.oy + tonumber(ty) * g.tm
  local out = rows.sorted or {}
  for i = rows.sortAt or 1, rows.n do
    local o = (i - 1) * 6
    if near[vals[o + 1]] then
      local a = math.max(0, math.min(g.k - 1, math.floor((vals[o + 2] - x0) / g.c)))
      local b = math.max(0, math.min(g.k - 1, math.floor((vals[o + 3] - y0) / g.c)))
      local l = out[b * g.k + a]
      if not l then l = {}; out[b * g.k + a] = l end
      l[#l + 1] = i
    end
    if untilMs and i % 256 == 0 and clock() > untilMs then
      rows.sorted, rows.sortAt = out, i + 1
      return nil
    end
  end
  rows.grass, rows.sorted, rows.sortAt = out, nil, nil
  return out
end

local function grassQueued() return S ~= nil and S.gpos <= #S.gqueue end

-- The camera is at (x, y): the cells of grass to make (nearest first) and to remove. Returns the number queued.
function M.updateGrass(x, y, now)
  local g = S and S.g
  if not g then return 0 end
  local l = g.at
  if l and not now and (x - l[1]) ^ 2 + (y - l[2]) ^ 2 < M.NEAR_MOVE_M ^ 2 then return grassQueued() and 1 or 0 end
  g.at = { x, y }
  local R, c = M.NEAR_M, g.c
  local function far2(a, b)              -- distance squared from (x, y) to the cell's square
    local dx = math.max(g.ox + a * c - x, 0, x - g.ox - (a + 1) * c)
    local dy = math.max(g.oy + b * c - y, 0, y - g.oy - (b + 1) * c)
    return dx * dx + dy * dy
  end
  local q, want = {}, {}
  for b = math.floor((y - R - g.oy) / c), math.floor((y + R - g.oy) / c) do
    for a = math.floor((x - R - g.ox) / c), math.floor((x + R - g.ox) / c) do
      local d = far2(a, b)
      local tk = math.floor(a / g.k) .. '_' .. math.floor(b / g.k)
      if d <= R * R and S.has[tk] and files.near(tk) then
        local ck = a .. '_' .. b
        want[ck] = true
        local cell = S.gcells[ck]
        if not (cell and cell.done) then
          q[#q + 1] = { ck = ck, key = tk, at = (b % g.k) * g.k + a % g.k, d = d, add = true }
        end
      end
    end
  end
  local out = (R + M.NEAR_HYST_M) ^ 2
  for ck, cell in pairs(S.gcells) do
    if not want[ck] and far2(cell.a, cell.b) > out then q[#q + 1] = { ck = ck, key = cell.key, d = 1e12, add = false } end
  end
  table.sort(q, function(p, r)
    if p.d ~= r.d then return p.d < r.d end
    return p.ck < r.ck
  end)
  S.gqueue, S.gpos, S.gready = q, 1, nil
  for ck in pairs(S.gprep) do                      -- (PREPARE: cells passed by before they were made)
    if not want[ck] then S.gprep[ck] = nil end
  end
  return #q
end

-- PREPARE: count the grass of the queue (its tiles parsed and sorted into cells) and make the matrices of the next
-- pass, until untilMs. Returns the load of that pass once it is ready, nil while not.
local function prepareGrass(clock, untilMs)
  local q, n = S.gqueue, 0
  for j = S.gpos, #q do
    local op = q[j]
    local cell = S.gcells[op.ck]
    if not op.add then
      n = n + (cell and cell.n or 0)
    else
      local g = S.gprep[op.ck]
      if not g then
        local rows = S.rows[op.key]
        if rows == nil then
          rows = parseRows(op.key, clock, math.max(0.5, untilMs - clock()))
          if rows == nil and S.rows[op.key] == nil then return nil end
        end
        local cells = rows and grassOf(op.key, rows, clock, untilMs) or {}
        if rows and not rows.grass then return nil end
        g = { rows = rows, list = cells[op.at] or {}, m = {} }
        S.gprep[op.ck] = g
        if clock() > untilMs then return nil end
      end
      n = n + 3 * (#g.list - (cell and cell.pos or 0))
    end
  end
  local quota = evenShare(n, M.GRASS_ITEMS)
  local left = quota
  for j = S.gpos, #q do
    local op = q[j]
    local cell = S.gcells[op.ck]
    if not op.add then
      left = left - (cell and cell.n or 0)
    else
      local g = S.gprep[op.ck]
      local from = (cell and cell.pos or 0) + 1
      local to = math.min(#g.list, from + math.ceil(left / 3) - 1)
      for k = from, to do
        if not g.m[k] then g.m[k] = matrixOf(g.rows, g.rows.d or g.rows, g.list[k]) end
        if k % 32 == 0 and clock() > untilMs then return nil end
      end
      left = left - 3 * (to - from + 1)
    end
    if left <= 0 then break end
  end
  return quota
end

-- (PREPARE: asked in the frames that wait for the gate too, so the next pass is made ready here)
function M.grassPending()
  if not grassQueued() then return false end
  local clock = S.clk
  if M.PREPARE and clock and S.gready ~= S.gpos then
    local t0 = clock()
    if prepareGrass(clock, t0 + M.PREPARE_MS) then S.gready = S.gpos end
    S.prepFrom, S.prepTo = t0, clock()
  end
  return true
end

-- Make and remove grass for at most budgetMs (nil: all). True when nothing is left.
function M.stepGrass(clock, budgetMs)
  if not grassQueued() then return true end
  local t0, prepTo = clock(), nil
  local quota, did = nil, 0
  if M.PREPARE then
    if budgetMs and budgetMs < 1000 then
      t0, prepTo = passStart(clock)
      quota = prepareGrass(clock, prepTo)
      if not quota then return false end
    end
    S.gready = nil
  end
  S.tm, S.clk = { parse = 0, new = 0, slowest = 0 }, clock
  local touched, key = false, nil
  local function over() return budgetMs and (clock() - t0 > budgetMs or quota and did >= quota) end
  while S.gpos <= #S.gqueue do
    local op = S.gqueue[S.gpos]
    local cell = S.gcells[op.ck]
    local rows = S.rows[op.key]
    if op.add and rows == nil then
      rows = parseRows(op.key, clock, budgetMs and M.PARSE_MS or nil)
      if rows == nil and S.rows[op.key] == nil then break end        -- parsed on in the next frame
    end
    if op.add and not cell then
      local a, b = op.ck:match('^(%-?%d+)_(%-?%d+)$')
      cell = { key = op.key, a = tonumber(a), b = tonumber(b), items = {}, types = {}, at = {}, n = 0 }
      S.gcells[op.ck] = cell
    end
    if op.add then
      local list = rows and grassOf(op.key, rows)[op.at] or {}
      local vals = rows and (rows.d or rows)
      local i = (cell.pos or 0) + 1
      local fd
      local function data()
        if fd then return fd end
        local bk = 'g' .. op.key                      -- a Forest for the grass of a tile
        local bl = S.blocks[bk] or sharedBlock()
        S.blocks[bk] = bl
        local f = bl and scenetree.findObjectById(bl.id)
        if not f then
          f = takeForest()
          bl = { id = f:getID(), tiles = 0 }
          S.blocks[bk] = bl
        end
        if not cell.forestId then cell.forestId = bl.id; bl.tiles = bl.tiles + 1 end
        fd = f:getData()
        return fd
      end
      local prep, tv = M.PREPARE, M.PREPARE and variantOf(op.key)
      local mats = prep and S.gprep[op.ck] and S.gprep[op.ck].m or {}
      while i <= #list do
        local r = list[i]
        local made
        if prep then
          made = makeReady(data, rows, vals, r, false, tv, mats[i])
          mats[i], did = nil, did + 3
        else
          made = make(data, rows, vals, r, false, op.key, clock)
        end
        if made then
          cell.n = cell.n + 1
          cell.items[cell.n], cell.types[cell.n], cell.at[cell.n] = made, vals[(r - 1) * 6 + 1], i
          S.gn = S.gn + 1
          touched, key = true, op.key
        end
        cell.pos = i
        i = i + 1
        if i % M.CHECK_EVERY == 0 and over() then break end
      end
      if i <= #list then break end
      cell.done, S.gprep[op.ck] = true, nil
    elseif cell then
      cell.done = nil
      local f = cell.forestId and scenetree.findObjectById(cell.forestId)
      local fd = f and f:getData()
      while cell.n > 0 do
        local it, ti = cell.items[cell.n], cell.types[cell.n]
        if fd and M.PREPARE then pcall(removeItem, fd, it)
        elseif fd then pcall(function() fd:removeItem(it) end) end
        did = did + 1
        cell.items[cell.n], cell.types[cell.n], cell.at[cell.n] = nil, nil, nil
        cell.n = cell.n - 1
        S.gn = S.gn - 1
        S.pop[ti] = (S.pop[ti] or 1) - 1
        S.stats.removed = S.stats.removed + 1
        touched, key = true, op.key
        if cell.n % M.CHECK_EVERY == 0 and over() then break end
      end
      cell.pos = cell.at[cell.n]                   -- wanted again half removed: it goes on from here
      if cell.n > 0 then break end
      local bk = 'g' .. cell.key
      local bl = cell.forestId and S.blocks[bk]
      if bl then
        leaveBlock(bl)
      end
      S.gcells[op.ck] = nil
    end
    S.gpos = S.gpos + 1
    if over() then break end
  end
  if touched then
    S.stats.touched = (S.stats.touched or 0) + 1
    S.stats.lastKey = string.format('%s grass, %d live; step %.0f ms: parse %.0f, new Forest %.0f, slowest item %.1f', key,
      S.gn, clock() - t0, S.tm.parse, S.tm.new, S.tm.slowest)
  end
  return not grassQueued()
end

-- The tiles round the car's whose woods are real trees: beyond them the joined canopy
function M.woods()
  local r = 0
  while r < M.RADIUS and (M.SHARE[r + 1] or 0) > M.SINGLE do r = r + 1 end
  return r
end

-- Does the Forest show tile key (made, no pass of it left in the queue)? (objects.lua: far trees drop then)
function M.made(key)
  local t = S and S.tiles[key]
  if not t or (t.share or 0) <= M.SINGLE then return false end      -- (its lone trees alone: the canopy is still its woods)
  for i = S.qpos, #S.queue do
    if S.queue[i].key == key then return false end
  end
  return true
end
-- Counters for the slow-frame log
function M.counts()
  if not S then return nil end
  return { made = S.stats.made, removed = S.stats.removed, touched = S.stats.touched or 0, lastKey = S.stats.lastKey }
end
-- Are trees of the near rings (WAVE_NEAR) still queued?
-- (PREPARE: asked in the frames that wait for the gate too, so the next pass is made ready here)
function M.nearPending()
  local near = S and S.qpos <= #S.queue and S.queue[S.qpos].near or false
  if near and M.PREPARE then prepareAhead(M.PREPARE_MS) end
  return near
end

-- Read (at most n) tree files of the ring just beyond RADIUS before the car gets there (a tile's JSON was read in
-- the frame its first item was made). Returns the number read.
function M.prefetch(cx, cy, n, clock, budgetMs)
  if not S or (S.aheadX == cx and S.aheadY == cy and not (M.PREPARE and S.qpos <= #S.queue)) then return 0 end
  budgetMs = budgetMs or M.PARSE_MS
  if M.PREPARE and clock and prepareAhead(math.min(budgetMs, M.PREPARE_MS)) then return 1 end
  -- a tile being parsed first, then the tiles of the queue, then the ring just beyond RADIUS
  if S.parsing then
    parseRows(S.parsing.key, clock, clock and budgetMs or nil)
    return 1
  end
  for j = S.qpos, #S.queue do
    local key = S.queue[j].key
    if S.rows[key] == nil and files.ready(key) then
      parseRows(key, clock, clock and budgetMs or nil)
      return 1
    end
  end
  local R, done = M.RADIUS + 1, 0
  for ty = cy - R, cy + R do
    for tx = cx - R, cx + R do
      local key = tx .. '_' .. ty
      if S.has[key] and S.rows[key] == nil and files.ready(key) then
        parseRows(key, clock, clock and budgetMs or nil)
        done = done + 1
        if done >= n then return done end
      end
    end
  end
  if done == 0 and not files.serving() then S.aheadX, S.aheadY = cx, cy end   -- no more looking until the tile changes
  return done
end

-- Remove every item and forget the queue (a long jump, or the end); the tiles' Forest objects go back to the pool.
-- Returns the number of items removed.
function M.clear()
  if not S then return 0 end
  local n, seen = 0, {}
  for _, t in pairs(S.tiles) do
    local f = t.forestId and scenetree.findObjectById(t.forestId)
    local fd = f and f:getData()
    if fd then for _, it in pairs(t.items) do pcall(function() fd:removeItem(it) end); n = n + 1 end end
    if t.forestId and not seen[t.forestId] then seen[t.forestId] = true; S.pool[#S.pool + 1] = t.forestId end
    if t.solid and S.markDirty then S.markDirty() end
  end
  for _, cell in pairs(S.gcells) do
    local f = cell.forestId and scenetree.findObjectById(cell.forestId)
    local fd = f and f:getData()
    if fd then for k = 1, cell.n do pcall(function() fd:removeItem(cell.items[k]) end); n = n + 1 end end
    if f and not seen[cell.forestId] then seen[cell.forestId] = true; S.pool[#S.pool + 1] = cell.forestId end
  end
  S.gcells, S.gqueue, S.gpos, S.gn, S.gprep, S.gready = {}, {}, 1, 0, {}, nil
  if S.g then S.g.at = nil end
  S.tiles, S.queue, S.qpos, S.blocks, S.fn, S.pop = {}, {}, 1, {}, {}, {}
  S.stats.removed = S.stats.removed + n
  return n
end

function M.stats()
  if not S then return nil end
  local tiles, items = 0, 0
  for _, t in pairs(S.tiles) do tiles = tiles + 1; items = items + t.n end
  return { tiles = tiles, items = items + S.gn, grass = S.gn, forests = S.nForest, newForests = S.stats.newForests or 0, shared = S.stats.shared or 0, free = #S.pool, queued = #S.queue - S.qpos + 1, made = S.stats.made,
           removed = S.stats.removed, failed = S.stats.failed, missingTypes = S.stats.missingTypes }
end

-- for tests
M._variantPath, M._variantOf = variantPath, variantOf

return M
