-- Ticino streaming: the objects of the 384 m tiles (tiles/o_<cx>_<cy>.json, blocks.py) around the car.
-- An object is in the scene while its tile is within its radius (Chebyshev, in tiles) of the car's tile, and
-- collides only within cfg.collisionRadius: collision is rebuilt from scratch by every be:reloadCollision
-- (BeamNG.Earth, docs/research/2026-10-12-engine-limits-and-worldgen.md 1.1), so only the objects next to the car
-- may collide. An object whose collision changes is made again (a warm shape costs ~0.02-0.07 ms).
-- The far ground tiles (far/f_<cx>_<cy>.cdae) are objects too: shown outside the terrain window, within farRadius.
-- The level's own shapes do not collide with their drawn meshes: their collision is in collision cells of cfg.colCell
-- m (col/c_<i>_<j>.bin, collision.py: welded, the terrain skin and houses simplified, one piece per ground type),
-- made as ProceduralMesh pieces that are not drawn, only within cfg.colRadius of the car's cell (our TSStatic shapes
-- cost ~3 us per unique triangle in a rebuild: 1.12 M in the 3 x 3 tiles of 384 m were 3.4 s of frozen physics at
-- every tile, in-game test 2026-10-26; EarthNG measured a ProceduralMesh at 0.27 us).

-- Tried on michi's PC (2026-10-28): small street clutter never collides (NO_COLLISION_SHAPES:
-- 60 % of the colliders); the collision cells can be 64 m (cfg.colDir, cfg.colCell of stream.json:
-- a rebuild costs ~0.15 us a cell triangle, 9 cells of 128 m in Lugano were 60-110 ms); colUrgent tells a rebuild for
-- the cells from one for props or trees only (stream.lua lets those wait). COL_LAZY > 0 re-centres the cells only when
-- the car's cell is more than COL_LAZY from their centre (tried with 1: too many triangles).

local files = require('ticino/files')

local M = {}

M.NO_COLLISION_SHAPES = { 'clutter_pallet', 'clutter_metal_bin', 'clutter_big_dustbin', 'clutter_metal_drum',
  'clutter_mailboxstand', 'clutter_plastic_chair', 'clutter_metal_chair', 'clutter_round_ptable',
  'clutter_round_mtable', 'clutter_pwood_table', 'clutter_sorting_bin', 'clutter_convexmirror' }
-- DYNAMIC: a dynamic TSStatic is drawn into every sun shadow cascade at every frame (no cached shadow map); a static
-- one only when the cached map is redrawn, which an added static object asks for (~6 ms, BeamNG.Earth farfield.lua).
-- Up to 2026-10-30 every streamed object was dynamic: ~5,600 objects in Lugano drawn into every cascade each frame
-- (suspected cause of 13 fps standing still against Italy's 81, PC test pending). Static, the map is redrawn only in
-- the frames that add objects.
M.DYNAMIC = false
-- SETTLE_MS > 0 (with DYNAMIC false): objects are made dynamic and turned static together once no object was made for
-- SETTLE_MS (at most 4 x SETTLE_MS after the first), so the cached shadow map is redrawn once per batch, not in every
-- frame that adds objects. Turning dynamic -> static at runtime works (PC test 2026-10-30: 14 -> 83 fps).
M.SETTLE_MS = 0
-- DYN_FLIP (settings "dynFlip", 2026-12-22): a burst frame
-- of the flight was ~50 ms = Lua ~24 (its budget) + RenderShadows ~20 + Render ~4 (rounds 3/4 logs; the analysis is
-- ticino_pari/analisi_stream.md in the project folder), and RenderShadows was ~20 ms in
-- EVERY frame that made a static object, whatever it made (1 object or 95, a far tile alone 19 ms): the cached sun
-- shadow map is redrawn once per frame that adds static objects. A dynamic object asks for no redraw (BeamNG.Earth,
-- the Malcantone's DYN_ALL: frames over 50 ms 313-422 -> 9), but is drawn into every shadow cascade each frame (Lugano
-- 14 fps all dynamic, 2026-10-30, with the empty material blocks of the cut shapes still in). With DYN_FLIP every
-- streamed TSStatic that does not collide is made dynamic, and turned static (one setField) in batches (flip(), one
-- frame at most every stream.FLIP_EVERY_MS) once its tile is within SHADOW_RING tiles of the car's: beyond that ring
-- (shadowDistance 800 m: ring 3 starts >= 768 m from the car) a dynamic object lies outside every cascade and costs no
-- shadow drawing, so the shadow map is redrawn once per batch instead of in every burst. Nothing is drawn differently:
-- a dynamic object casts its shadow too. Colliders are made static (rare, near frames). FLIP_MODE 'remake': the static
-- one is a new object of the (now loaded) shape and the dynamic one is deleted, in case setField at runtime does not
-- take (the SETTLE_MS test of 2026-10-30 said a flipped object stayed costly; setDynamic(false) on all live said it
-- worked: both before the material block fix, so neither is sure).
M.DYN_FLIP = true
M.SHADOW_RING = 3
M.FLIP_MODE = 'flip'
M.FLIP_MAX = 400           -- objects turned static in one flip() call at most (the rest in the next one)
-- FAR_DYNAMIC (settings "farDynamic"): the far ground, far trees and far houses made dynamic and left so: they lie
-- beyond the terrain window (far ground >= 384 m, most beyond the 800 m of the shadows) and are simple meshes, while
-- each one made static redrew the shadow map (27 bursts a flight made only far shapes and still had RenderShadows 19 ms)
M.FAR_DYNAMIC = true
-- NO_SHADOW_GROUPS (settings "noShadowGroups"): groups whose objects cast no shadow (castShadows false). Only for flat
-- things lying on something that casts the same shadow (road markings on the road), to measure what the shadow
-- casters of a redraw cost; terrain_skin (the cut slopes, 1,520 pieces / 1.9 GB in ti_0_0+ti_0_1, the heaviest group)
-- needs a look at the slopes' shadows in screenshots before it may go in.
M.NO_SHADOW_GROUPS = {}
-- the largest radius (tiles) of a group, under the build's own r: small clutter at 2 tiles (up to 960 m) was 2,609 of
-- the 5,640 objects round a dense tile, each a draw call for something a few pixels high (render CPU-bound, 2026-10-30)
M.GROUP_R = { ['props/street_life'] = 1, ['props/delineators'] = 1, ['props/shopfronts'] = 1,
              ['props/osm/furniture'] = 1, ['roads/markings'] = 2 }
-- VIEW_K: an object's radius no larger than VIEW_K times the distance its shape was planned to be drawn at (tile field "v",
-- m, view_dist.py). 0: the group's radius alone. Lugano, counted from the slice along the PC's lap: 8,249 objects alive on
-- average, 5,070 with 2, 5,940 with 3; as many made as before. The game draws them farther than planned (view_dist.py). 3
-- since 2026-12-24: photos of Lugano show nothing going, 1.2 GB less memory. An entry without "v" (a zone sliced before the
-- field) keeps its group's radius.
M.VIEW_K = 3
M.COL_LAZY = 0             -- 1 tried: 25 cells of 128 m were 1.1 M triangles, a rebuild 170-250 ms in Lugano
M.SLOW_SPAWN_MS = 40       -- an object (or far tile) that takes longer to make is logged with its shape
M.CACHE_TILES = 400
-- Tile files are read ahead (prefetch) for at most this many ms of Lua a frame, an entry at a time, instead of one
-- jsonDecode of the whole file (up to 52 kB in Bellinzona) in one frame. 0: whole files, as before 2026-12-23.
M.PARSE_MS = 2
-- A tile still within reach of the car (maxRadius + 1) never leaves the cache: first in, first out dropped tiles in use
-- after ~12 tiles of a straight drive (2 with the light preset), and the next retarget() decoded them again in its one
-- frame. false: as before.
M.CACHE_KEEP_NEAR = true
M.FAR_SHAPE = '/levels/%s/far/f_%d_%d.cdae'
-- The base's own far tiles (stream.json farFine, farlod.build_fine: the slices' far tiles made again with the far
-- ground's normals; the slices' lean 45 degrees at every border, a line of shade along every tile edge seen from the
-- air): in the base, so loaded as they are, never waited for from the Ticino server.
M.USE_FAR_FINE = true
M.TILE_FILE = '/levels/%s/tiles/o_%d_%d.json'
M.COL_FILE = '/levels/%s/col/c_%d_%d.bin'
M.COL_XY_OFF_CM = 16384     -- collision.XY_OFF_CM
M.COL_HYST_M = 16          -- the car's collision cell changes only this far past its edge
-- Collision cells along the way instead of the 3 x 3 square round the car. Every new set of cells ends in a
-- be:reloadCollision, which costs ~7.2 ms + 0.21 ms per 1,000 triangles of the live cells (191 rebuilds of the PC
-- flights of 2026-12-21, R2 0.90): the square asks for one at every cell side crossed, i.e. every 64 m or less. With
-- COL_AHEAD_M > 0 the set changes only when a cell with collision within COL_NEED_M of the car is not in it, and the
-- new one holds the cells within COL_SIDE_M of the line COL_AHEAD_M long in front of the car: a third of the rebuilds
-- on a straight road, half in the bends, about as many triangles each. 0: the square.
M.COL_AHEAD_M = 160
M.COL_NEED_M = 56          -- what the square guarantees: a cell (64 m) minus its hysteresis (8 m)
M.COL_SIDE_M = 60
-- A new set is up to 12 cells instead of 3, made a few pieces every third frame, and the rebuild waited for the last of
-- them: the car caught up with the missing cells (tests/col_ahead_edge.lua). When a cell this near is made and not yet in
-- the physics, and no other one this near is still to make, the rebuild comes before the farther ones.
M.COL_HURRY_M = 28         -- 40 asked for 70 rebuilds along the Lugano lap (flown: 71 slow ones), 28 for 49, 0 for 41
-- COL_HURRY_S: that distance is no more than the car drives in so many seconds (speed: stream.lua, m/s). 0: COL_HURRY_M always
M.COL_HURRY_S = 1
M.speed = nil
-- COL_ROAD_M > 0: the cells ahead lie along the road for this many metres instead of on a straight line of COL_AHEAD_M (way.lua:
-- the minimap's roads, straight on at the junctions), and along the first COL_BRANCH_M of the other roads there. No road
-- next to the car: the straight line. What the car needs near it (COL_NEED_M, COL_HURRY_M) is the same. 0: off.
M.COL_ROAD_M = 0
M.COL_BRANCH_M = 50
M.COL_PREPARE = true       -- pieces read in the frames that wait for the gate (prepareCols)
-- The far trees, the far houses and the far ground wanted depend on the car's tile only: with FAR_ONCE a call for the
-- same tile (the terrain move; the far houses' second call at a tile change) does not work them out again, it only hides
-- and shows the far tiles of the new window. 3 to 10 ms less Lua in the frame of a terrain move.
M.FAR_ONCE = true
-- SPLIT_MS > 0: the work of a tile change in slices of about this many ms of Lua, one a frame, instead of all of it in
-- the frame in which the car enters the tile (simulator, 2026-12-23, Manno - Agno, 5 tile changes: 10-25 ms of Lua in
-- that frame: the tiles' objects compared 1-3 ms, the queue's order 3-4, the far houses worked out twice 1-2 each, the
-- far ground 1, the far trees 0.6; with 2: 3-5.5 ms). The slices run from settle(), which stream.lua calls first in
-- every frame. Until the last one no streamed object is made or deleted (far shapes out of reach go in their slice,
-- not gated, as before) and the queue says "near objects pending", so stream.lua waits with everything behind them,
-- and its call for them (step) works on one more slice: the scene the slices compare with stands still, and the queues
-- they leave are the same as in one frame (tests/retarget_split.lua). The collision cells do not wait. A tile change
-- of more than SPLIT_TILES from the last finished one, a jump, setCollision() and the like do all of it at once, as
-- before. 0: as before.
M.SPLIT_MS = 2
M.SPLIT_TILES = 2
M.HOUSES_AHEAD = 1.5       -- rings: the houses beyond the near ring come this much before the rest of their ring. In
                           -- Lugano 2,500 of the 9,200 objects round the car are houses, and until a tile's are all
                           -- made its far houses (plain walls) stay over them: 130 such tiles a minute after a jump
                           -- (PC 2026-12-26). The dressing, roads and walls of those rings follow. 0: ring by ring
M.WAVE_DEL_AT = 99         -- objects that went out of range (and only drew) are deleted after every new one is made:
                           -- at 33 m/s the deletions took their share of the bursts while 2,776 objects waited (PC
                           -- flight 2026-10-30, 1,620 live of ~3,400); was 1.5 (after the rings 0 and 1)

-- keys of an entry that are not engine fields
local SKIP = { class = true, p = true, q = true, s = true, g = true, r = true, name = true }

local function fieldStr(v)
  local t = type(v)
  if t == 'table' then
    local parts = {}
    for i, x in ipairs(v) do parts[i] = tostring(x) end
    return table.concat(parts, ' ')
  elseif t == 'boolean' then
    return v and '1' or '0'
  end
  return tostring(v)
end
M.fieldStr = fieldStr

local S = nil     -- state: cfg, level, group, tiles (cache), live, farLive, queue, stats
local farSets     -- the far trees and far houses of the base (far sets, below)
local bldHold     -- a streamed house's deletion waits for its far houses (far buildings, below)

-- A tile or cell key as a number: a set of 307,000 "x_y" strings (colCells) made every Lua garbage collection
-- cycle sweep them (a full collection of that set alone 47-51 ms in luajit, as numbers 2 ms).
local function nk(a, b) return (a + 32768) * 65536 + (b + 32768) end
local function numSet(keys)
  local set, n = {}, 0
  for _, k in ipairs(keys or {}) do
    local a, b = k:match('^(-?%d+)_(-?%d+)$')
    if a then set[nk(tonumber(a), tonumber(b))] = true; n = n + 1 end
  end
  return set, n
end

M.nightWindows = {}        -- id -> the night colour of the live nightEmissive shapes (lit windows, signs): lamps.lua too
M.night = false            -- is it night? (lamps.lua): a nightEmissive shape is made with the colour of now
M.nightLights = {}         -- id -> { x, y } of the live street lamp lights: lamps.lua switches them (the game does not)

function M.init(cfg, level, group)
  M.nightLights, M.nightWindows = {}, {}
  S = { cfg = cfg, level = level, group = group, tiles = {}, tileOrder = {}, live = {}, farLive = {},
        queue = {}, qpos = 1, colDirty = false, maxR = 0,
        stats = { created = 0, deleted = 0, failed = 0, tilesRead = 0 }, fresh = {} }
  S.maxR = cfg.maxRadius or 6
  S.noCol = {}                      -- groups that never collide (setCollision)
  S.farQueue, S.farPos = {}, 1
  S.has = cfg.tiles or {}
  S.farHas, cfg.farCount = numSet(cfg.far)
  cfg.far = nil                     -- the list is garbage now (numSet: no string a far tile in the live heap)
  S.farFine = M.USE_FAR_FINE and type(cfg.farFine) == 'string' and cfg.farFine ~= '' and ('/levels/%s/' .. cfg.farFine)
    or nil
  S.failedKey = {}                  -- entries whose object could not be made (far houses do not wait for them)
  farSets(cfg)
  S.col = { size = cfg.colCell, R = (cfg.colRadius or 1) + M.COL_LAZY, has = {}, live = {}, cell = nil, queue = {},
            types = cfg.colGroundTypes or {} }
  S.noColShape = {}
  S.shapeFile = {}
  S.dynLive, S.flipQ = {}, {}
  -- the cells of 64 m (stream.json colCell; colDir if not col: the rebuild cost follows the cells' triangles)
  M.COL_FILE = '/levels/%s/' .. (cfg.colDir or 'col') .. '/c_%d_%d.bin'
  if cfg.colCell and cfg.colCell < 128 then M.COL_HYST_M = cfg.colCell / 8 end
  S.col.has = numSet(cfg.colCells)
  cfg.colCells = nil
end

-- The end of the JSON object that starts at s:sub(p, p) == '{' (the place of its closing brace), or nil
local function objectEnd(s, p)
  local find, byte = string.find, string.byte
  local depth, q = 0, p
  while true do
    q = find(s, '[{}"]', q)
    if not q then return nil end
    local c = byte(s, q)
    if c == 123 then depth = depth + 1
    elseif c == 125 then
      depth = depth - 1
      if depth == 0 then return q end
    else                                     -- a string: its closing quote, over the escapes
      while true do
        q = find(s, '["\\]', q + 1)
        if not q then return nil end
        if byte(s, q) == 34 then break end
        q = q + 1
      end
    end
    q = q + 1
  end
end

-- An entry of a tile as the streamer keeps it
local function addEntry(t, e)
  local i = #t + 1
  t[i] = e
  local cap = e.g and M.GROUP_R[e.g]
  if cap and (e.r or 0) > cap then e.r = cap end
  if M.VIEW_K > 0 and e.v and e.r then      -- never under 1: the tiles next to the car's
    e.r = math.min(e.r, math.max(1, math.ceil(e.v * M.VIEW_K / (S.cfg.cell * S.cfg.square))))
  end
  if e.g == M.FAR_BLD_GROUP then          -- the houses' indices (bldMade)
    t.bld = t.bld or {}
    t.bld[#t.bld + 1] = i
  end
end

local function remember(key, t)
  S.tiles[key] = t
  S.tileOrder[#S.tileOrder + 1] = key
  S.stats.tilesRead = S.stats.tilesRead + 1
  local c, R = M.CACHE_KEEP_NEAR and S.centre, S.maxR + 1
  local tries = #S.tileOrder
  while #S.tileOrder > M.CACHE_TILES and tries > 0 do
    tries = tries - 1
    local old = table.remove(S.tileOrder, 1)
    local x, y = old:match('^(%-?%d+)_(%-?%d+)$')
    if c and math.max(math.abs(tonumber(x) - c[1]), math.abs(tonumber(y) - c[2])) <= R then
      S.tileOrder[#S.tileOrder + 1] = old
    else
      S.tiles[old] = nil
    end
  end
end

-- The entries of tile (cx, cy), its file read and decoded if need be; clock and budgetMs: at most that long in this
-- call (then nil, and the next call goes on; prefetch), without them to the end.
local function tile(cx, cy, clock, budgetMs)
  local key = cx .. '_' .. cy
  local t = S.tiles[key]
  if t ~= nil then return t or nil end
  if not S.has[key] then
    S.tiles[key] = false
    return nil
  end
  if not files.near(key) then return nil end          -- served and not there yet: asked again at refresh()
  local sliced = (M.PARSE_MS or 0) > 0
  local ps = S.parsing
  local t0 = clock and clock()
  if not ps or ps.key ~= key then
    ps = { key = key, cx = cx, cy = cy, txt = readFile(files.map(string.format(M.TILE_FILE, S.level, cx, cy))) or '',
           t = {}, pos = 2 }
    if sliced and ps.txt:sub(1, 1) ~= '[' then sliced = false end
  end
  if not budgetMs then S.stats.tilesSync = (S.stats.tilesSync or 0) + 1 end
  local ok = false
  if sliced then
    local txt = ps.txt
    ok = true
    while true do
      local p = txt:find('[^%s,]', ps.pos)
      if not p or txt:byte(p) == 93 then ok = p ~= nil; break end      -- the closing bracket: done
      local e = txt:byte(p) == 123 and objectEnd(txt, p)
      local good, v = false, nil
      if e then good, v = pcall(jsonDecode, txt:sub(p, e)) end
      if not good or type(v) ~= 'table' then ok = false; break end
      addEntry(ps.t, v)
      ps.pos = e + 1
      if budgetMs and clock() - t0 > budgetMs then
        S.parsing = ps
        return nil
      end
    end
    t = ok and ps.t
  end
  if S.parsing and S.parsing.key == key then S.parsing = nil end
  if not ok then                                      -- the whole file at once (PARSE_MS 0, or nothing we can cut)
    local good, data = pcall(jsonDecode, ps.txt)
    t = false
    if good and type(data) == 'table' then
      t = {}
      for _, e in ipairs(data) do addEntry(t, e) end
    end
  end
  remember(key, t)
  return t or nil
end
M._tile = function(cx, cy, clock, budgetMs) return tile(cx, cy, clock, budgetMs) end      -- (tests)

-- The shape file to load: the zones' shapes are compiled to .cdae at build time (dae2cdae.py: no Collada import while
-- driving). Should a tile name a .cdae that is not installed (an older zone zip beside a newer one) the .dae is
-- taken, and a .dae with a .cdae beside it takes the .cdae. Cached by name.
-- may a shape be made now? (stream.lua sets texwarm.shapeReady: sign plates warmed first)
M.warmReady = function() return true end

local function shapeFile(name)
  local v = S.shapeFile[name]
  if v then return v end
  v = name
  if FS and type(name) == 'string' then
    local low = name:lower()
    if low:sub(-5) == '.cdae' then
      if not FS:fileExists(name) and FS:fileExists(name:sub(1, -6) .. '.dae') then v = name:sub(1, -6) .. '.dae' end
    elseif low:sub(-4) == '.dae' then
      if FS:fileExists(name:sub(1, -5) .. '.cdae') then v = name:sub(1, -5) .. '.cdae' end
    end
  end
  S.shapeFile[name] = v
  return v
end
M.shapeFile = function(name) return shapeFile(name) end

-- every live object and far tile static or dynamic (A/B test from the console: ticino_stream.setDynamic(true/false))
function M.setDynamic(on)
  M.DYNAMIC = on and true or false
  local n = 0
  local function set(id)
    local o = id and scenetree.findObjectById(id)
    if o and o:getClassName() == 'TSStatic' then o:setField('dynamic', 0, M.DYNAMIC and 'true' or 'false'); n = n + 1 end
  end
  for _, l in pairs(S.live or {}) do set(l.id) end
  for _, f in pairs(S.farLive or {}) do set(f.id) end
  return n
end

local function wantDynamic() return M.DYNAMIC or M.SETTLE_MS > 0 end
local function fresh(id)
  if M.DYNAMIC or M.SETTLE_MS <= 0 or not id then return end
  S.fresh[#S.fresh + 1] = id
end

-- distinct shape files made this session: BeamNG.Earth measured the frame cost growing ~0.3 ms per 1,000 distinct
-- shapes ever loaded in a session (the counts line shows how many ours are)
local function seen(name)
  if not name then return end
  S.seen = S.seen or {}
  if S.seen[name] then return end
  S.seen[name] = true
  S.nSeen = (S.nSeen or 0) + 1
  S.lastSeen = name
end

-- the fresh dynamic objects turned static in one frame: true when it did (stream.lua calls it every frame)
function M.settle(clock)
  if S and (M.SPLIT_MS > 0 or S.split or (S.sliceMs or 0) > 0) then M.stepSplit(clock) end
  local f = S and S.fresh
  if not f or #f == 0 then return false end
  local t = clock()
  if #f ~= S.freshSeen then                 -- made one since the last call
    if (S.freshSeen or 0) == 0 then S.freshT0 = t end
    S.freshSeen, S.freshLast = #f, t
  end
  if t - (S.freshLast or t) < M.SETTLE_MS and t - (S.freshT0 or t) < 4 * M.SETTLE_MS then return false end
  local n = 0
  for _, id in ipairs(f) do
    local o = scenetree.findObjectById(id)
    if o then o:setField('dynamic', 0, 'false'); n = n + 1 end
  end
  S.fresh, S.freshSeen = {}, 0
  S.stats.settled = (S.stats.settled or 0) + n
  S.stats.settles = (S.stats.settles or 0) + 1
  return true, n
end

local noShadow = {}       -- group -> true (NO_SHADOW_GROUPS as a set, made again when the list changes)
local noShadowOf = nil
local function castsNoShadow(g)
  if noShadowOf ~= M.NO_SHADOW_GROUPS then
    noShadow, noShadowOf = {}, M.NO_SHADOW_GROUPS
    for _, n in ipairs(M.NO_SHADOW_GROUPS or {}) do noShadow[n] = true end
  end
  return g ~= nil and noShadow[g] == true
end

-- "255 214 160" (nightEmissiveColor) as the instance colour the material's glow is multiplied with
local function nightColour(e)
  local r, g, b = tostring(e.nightEmissiveColor or ''):match('([%d.]+)%s+([%d.]+)%s+([%d.]+)')
  return string.format('%.3f %.3f %.3f 1', (r or 255) / 255, (g or 255) / 255, (b or 255) / 255)
end

-- dyn: made dynamic (DYN_FLIP); nil: as wantDynamic()
local function spawn(e, col, dyn)
  local o = createObject(e.class)
  if not o then return nil end
  for k, v in pairs(e) do
    if k == 'shapeName' then
      o:setField(k, 0, shapeFile(v))
    elseif not SKIP[k] then
      o:setField(k, 0, fieldStr(v))
    end
  end
  if e.class == 'TSStatic' then
    o:setField('collisionType', 0, col and (e.collisionType or 'Visible Mesh Final') or 'None')
    o:setField('dynamic', 0, (dyn or wantDynamic()) and 'true' or 'false')
    if e.nightEmissive then o:setField('instanceColor', 0, M.night and nightColour(e) or '0 0 0 1') end
    if castsNoShadow(e.g) then o:setField('castShadows', 0, 'false') end
  end
  o.canSave = false
  local p = e.p
  o:setPosition(vec3(p[1], p[2], p[3]))
  o:registerObject(e.name or '')
  if e.q then o:setPosRot(p[1], p[2], p[3], e.q[1], e.q[2], e.q[3], e.q[4]) end
  if e.s then o:setScale(vec3(e.s[1], e.s[2], e.s[3])) end
  S.group:addObject(o)
  if e.class == 'TSStatic' and not dyn then fresh(o:getID()) end
  if e.nightEmissive and e.class == 'TSStatic' then M.nightWindows[o:getID()] = nightColour(e) end
  if e.nightLight and e.class ~= 'TSStatic' then M.nightLights[o:getID()] = { p[1], p[2] } end
  return o:getID()
end
M._spawn = spawn

-- DYN_FLIP: the live dynamic objects (key -> { tx, ty }) and the keys to turn static (flip)
local function flipWanted(key, rec)
  if rec.q then return end
  rec.q = true
  S.flipQ[#S.flipQ + 1] = key
end

local function delete(id)
  M.nightLights[id], M.nightWindows[id] = nil, nil
  local o = scenetree.findObjectById(id)
  if o then o:delete() end
end

-- Is the shape one of NO_COLLISION_SHAPES? (cached by shape name)
local function clutter(shape)
  if not shape then return false end
  local v = S.noColShape[shape]
  if v == nil then
    v = false
    local s = string.lower(shape)
    for _, p in ipairs(M.NO_COLLISION_SHAPES) do
      if s:find(p, 1, true) then v = true; break end
    end
    S.noColShape[shape] = v
  end
  return v
end

-- Can this entry collide at all (its own collisionType, the groups switched off by setCollision, the clutter)?
local function canCollide(e)
  return e.class == 'TSStatic' and e.collisionType ~= 'None' and not S.noCol[e.g or ''] and not clutter(e.shapeName)
end

-- Distance (Chebyshev, tiles) of tile (tx, ty) from (cx, cy); nil when there is no centre yet
local clock_ = os.clock    -- the caller's ms clock (step/stepDels set it)

local function dist(tx, ty, c)
  if not c then return math.huge end
  return math.max(math.abs(tx - c[1]), math.abs(ty - c[2]))
end

-- the radii an object of the tile can change state at (its r values and the collision radius), sorted
local function thresholds(t)
  if t.th then return t.th end
  local seen, th = { [S.cfg.collisionRadius or 1] = true }, { S.cfg.collisionRadius or 1 }
  for _, e in ipairs(t) do
    local r = e.r or 0
    if not seen[r] then seen[r] = true; th[#th + 1] = r end
  end
  table.sort(th)
  t.th = th
  return th
end

-- The changes of the objects of tile (tx, ty) = tk (its entries t) when its distance goes from d0 to d1, added to the
-- lists dels, cols (collision changes) and adds
local function tileOps(t, tk, tx, ty, d0, d1, dels, cols, adds)
  local colR = S.cfg.collisionRadius or 1
  local lo, hi = math.min(d0, d1), math.max(d0, d1)
  local cross = false
  for _, r in ipairs(thresholds(t)) do
    if lo <= r and r < hi then cross = true; break end
  end
  if not cross then return end
  for i, e in ipairs(t) do
    local w1 = d1 <= (e.r or 0)
    local c1 = w1 and canCollide(e) and d1 <= colR
    local key = tk .. '#' .. i
    local l = S.live[key]
    if not w1 then
      if l then dels[#dels + 1] = { key, e, tx, ty } end
    elseif not l then
      local op = { key, e, tx, ty }
      if c1 then cols[#cols + 1] = op else adds[#adds + 1] = op end
    elseif l.col ~= c1 then
      cols[#cols + 1] = { key, e, tx, ty }
    end
  end
end

-- visit(tx, ty, tk, d0, d1) for every tile there is whose distance changes from the car's tile old to new, each once
local function eachMoved(old, new, visit)
  local R, seen = S.maxR, {}
  for _, c in ipairs({ new, old }) do
    for ty = c[2] - R, c[2] + R do
      for tx = c[1] - R, c[1] + R do
        local tk = tx .. '_' .. ty
        if not seen[tk] then
          seen[tk] = true
          local d0, d1 = dist(tx, ty, old), dist(tx, ty, new)
          if d0 ~= d1 and S.has[tk] then visit(tx, ty, tk, d0, d1) end
        end
      end
    end
  end
end

-- the order of the wave (michi, 2026-10-29: "prima le cose vicine, poi quelle lontane a onda"): the colliders and
-- the deletions of colliders first (physics), then the drawn objects tile ring by tile ring from the car outwards,
-- the deletions of the objects that only drew after the rings up to WAVE_DEL_AT, the outer rings last. What was
-- still queued for the last tile is sorted in again by its distance from the new one.
-- An entry's place: -1 when its collision changes, WAVE_DEL_AT when it only goes, else its tile's ring
local function prio(op, new)
  local e, d = op[2], dist(op[3], op[4], new)
  local colR = S.cfg.collisionRadius or 1
  local want = d <= (e.r or 0)
  local c1 = want and canCollide(e) and d <= colR
  local l = S.live[op[1]]
  if (l and l.col or false) ~= c1 then return -1 end
  if not want then return M.WAVE_DEL_AT end
  if d > 1 and e.g == M.FAR_BLD_GROUP then return math.max(1.1, d - M.HOUSES_AHEAD) end
  return d
end

-- q, sorted by prio, becomes the queue of the car's tile new
local function setQueue(q, new)
  local nCol = 0
  while nCol < #q and q[nCol + 1][5] < 0 do nCol = nCol + 1 end
  local dFrom = #q + 1        -- the deletions of drawn objects are the tail of the queue (stepDels takes them from there)
  while dFrom > nCol + 1 and q[dFrom - 1][5] == M.WAVE_DEL_AT do dFrom = dFrom - 1 end
  S.queue, S.qpos = q, 1
  S.colQEnd, S.delFrom = nCol, dFrom
  S.cell = new
  -- DYN_FLIP: the dynamic objects that came within SHADOW_RING of the new tile are turned static by the next flip()
  if next(S.dynLive) then
    for key, rec in pairs(S.dynLive) do
      if not rec.q and dist(rec[1], rec[2], new) <= M.SHADOW_RING then flipWanted(key, rec) end
    end
  end
end

local startSplit, finishSplit, splitFar, slice      -- (SPLIT_MS, below)

-- The car is in tile (cx, cy): queue the changes of every tile whose distance crossed one of its thresholds.
-- Returns the number of operations queued.
function M.retarget(cx, cy)
  if startSplit(cx, cy) then return #S.queue - S.qpos + 1 end
  finishSplit()
  local old, new = S.cell, { cx, cy }
  S.centre = new                    -- the tiles round it stay in the cache (remember)
  local dels, cols, adds = {}, {}, {}
  eachMoved(old, new, function(tx, ty, tk, d0, d1)
    local t = tile(tx, ty)
    if t then tileOps(t, tk, tx, ty, d0, d1, dels, cols, adds) end
  end)
  local q = {}
  for _, list in ipairs({ dels, cols, adds }) do
    for _, op in ipairs(list) do q[#q + 1] = op end
  end
  for i = S.qpos, #S.queue do q[#q + 1] = S.queue[i] end
  for i, op in ipairs(q) do op[5], op[6] = prio(op, new), i end
  table.sort(q, function(a, b)
    if a[5] ~= b[5] then return a[5] < b[5] end
    return a[6] < b[6]
  end)
  setQueue(q, new)
  -- the far houses again with the new tile read: inner tiles whose houses are still to make get their far ones
  if S.fb and S.fb.any then
    M.updateFarBld(cx, cy)
    S.bldFor = new                  -- (FAR_ONCE: updateFar, called next, need not do it again)
  end
  return #q
end

-- Work through the queue for at most budgetMs (clock: ms function; nil: all of it, or up to the ring untilRing).
-- Each entry brings one object to what the car's tile wants NOW (an entry queued for an earlier tile may have nothing
-- left to do). Returns true when the queue is empty.
-- Bring one object to what the car's tile wants NOW (an entry queued for an earlier tile may have nothing left to do).
-- Returns true when it spawned a heavy object.
local function apply(op)
  local key, e = op[1], op[2]
  local colR = S.cfg.collisionRadius or 1
  local d = dist(op[3], op[4], S.cell)
  local want = d <= (e.r or 0)
  local col = want and canCollide(e) and d <= colR
  local l = S.live[key]
  -- a house out of range waits for the far houses of its tile (bldHold puts it back in the queue when they are made)
  if l and not want and e.g == M.FAR_BLD_GROUP and bldHold(op) then return false end
  if l and (not want or l.col ~= col) then
    delete(l.id)
    S.live[key] = nil
    S.dynLive[key] = nil
    S.stats.deleted = S.stats.deleted + 1
    l = nil
  end
  if want and not l then
    local ts = clock_()
    local dyn = M.DYN_FLIP and not col and e.class == 'TSStatic' and not wantDynamic() or nil
    local ok, id = pcall(spawn, e, col, dyn)
    local dts = clock_() - ts
    if dts > M.SLOW_SPAWN_MS then
      log('W', 'ticino', string.format('slow object %.0f ms: %s', dts, tostring(e.shapeName or e.class)))
    end
    if dts > (S.stats.maxSpawn or 0) then S.stats.maxSpawn, S.stats.maxShape = dts, e.shapeName or e.class end
    S.stats.spawnMs = (S.stats.spawnMs or 0) + dts
    if ok and id then
      S.live[key] = { id = id, col = col, dyn = dyn }
      S.failedKey[key] = nil
      if dyn then
        local rec = { op[3], op[4] }
        S.dynLive[key] = rec
        S.stats.dynMade = (S.stats.dynMade or 0) + 1
        if d <= M.SHADOW_RING then flipWanted(key, rec) end
      end
      if col then S.colDirty = true; S.stats.colMade = (S.stats.colMade or 0) + 1 end
      S.stats.created = S.stats.created + 1
      seen(e.shapeName)
    else
      S.failedKey[key] = true
      S.stats.failed = S.stats.failed + 1
      if S.stats.failed <= 20 then log('W', 'ticino', 'object not made: ' .. tostring(e.shapeName) .. ' ' .. tostring(id)) end
    end
    return dts > M.SLOW_SPAWN_MS
  end
  return false
end

-- Work through the queue for at most budgetMs (clock: ms function; nil: all of it, or up to the ring untilRing).
-- Returns true when the queue is empty.
function M.step(clock, budgetMs, untilRing)
  if S.split then                    -- (SPLIT_MS) with a budget one more slice, without one the caller needs it now
    if budgetMs then slice(clock) else finishSplit() end
    if S.split then return false end
  end
  if budgetMs and (S.sliceMs or 0) > 0 then budgetMs = math.max(1, budgetMs - S.sliceMs) end
  clock_ = clock
  local t0 = clock()
  local q = S.queue
  -- shapes whose sign plates are warm now go back to the head of the queue (warmReady, texwarm.lua)
  local w = S.waitWarm
  if w and #w > 0 then
    for i = #w, 1, -1 do
      local op = w[i]
      if M.warmReady(shapeFile(op[2].shapeName), clock) then
        table.remove(w, i)
        if S.qpos > 1 then S.qpos = S.qpos - 1; q[S.qpos] = op else table.insert(q, 1, op) end
      end
    end
  end
  while S.qpos <= #q do
    local op = q[S.qpos]
    if untilRing and (op[5] or 0) > untilRing then break end
    S.qpos = S.qpos + 1
    local e = op[2]
    if e.shapeName and not S.live[op[1]] and not M.warmReady(shapeFile(e.shapeName), clock) then
      S.waitWarm = S.waitWarm or {}
      S.waitWarm[#S.waitWarm + 1] = op
      S.stats.warmHeld = (S.stats.warmHeld or 0) + 1
      goto continue
    end
    local heavy = apply(op)
    -- one heavy object a frame: a second one after it would add its cost to the same frame (with no budget, at a
    -- jump while the game is paused, the step goes on: it made one object of a new zone and left the rest crawling)
    if budgetMs and ((heavy and not M.BURSTING) or clock() - t0 > budgetMs) then break end
    ::continue::
  end
  -- far houses over tiles whose streamed houses are made now go (looked at every 500 ms at most): the queue may run for
  -- minutes after a jump, the idle frames that drop them would not come before
  if S.fb and S.fb.any then M.dropFarBld(clock) end
  return S.qpos > #q and not (S.waitWarm and #S.waitWarm > 0)
end

-- The deletions of drawn objects that went out of range, from the tail of the queue, for at most budgetMs: they wait
-- behind every new object (WAVE_DEL_AT), and at 33 m/s with one burst a second they never came (PC flight B
-- 2026-10-31: 10,649 live objects and 45,524 queued after 5 min). Returns the number done.
function M.stepDels(clock, budgetMs)
  if S.split then return 0 end
  clock_ = clock
  local t0, n = clock(), 0
  local q = S.queue
  while #q >= math.max(S.delFrom or #q + 1, S.qpos) do
    local op = q[#q]
    q[#q] = nil
    apply(op)
    n = n + 1
    if clock() - t0 > budgetMs then break end
  end
  return n
end

-- Read (at most n) tile files the next move may need, one ring beyond the largest radius, so that retarget finds them
-- read; with a clock for at most budgetMs (PARSE_MS) of Lua, the rest of the file in the next calls. Returns the
-- number worked on (0: all are read).
function M.prefetch(n, clock, budgetMs)
  local c = S.cell
  if not c or S.readAhead == c then return 0 end
  if clock and (M.PARSE_MS or 0) > 0 then budgetMs = budgetMs or M.PARSE_MS else clock, budgetMs = nil, nil end
  if S.parsing and files.ready(S.parsing.key) then
    tile(S.parsing.cx, S.parsing.cy, clock, budgetMs)
    return 1
  end
  local R = S.maxR + 1
  local done = 0
  for ty = c[2] - R, c[2] + R do
    for tx = c[1] - R, c[1] + R do
      local key = tx .. '_' .. ty
      if S.has[key] and S.tiles[key] == nil and files.ready(key) then
        tile(tx, ty, clock, budgetMs)
        done = done + 1
        if done >= n then return done end
      end
    end
  end
  if done == 0 and not files.serving() then S.readAhead = c end    -- no more looking until the car's tile changes
  return done
end

-- Rebuild collision if a collider came or went; returns ms spent (0 when nothing to do).
function M.reloadCollisionIfDirty(clock)
  if not S.colDirty then return 0 end
  local t0 = clock()
  if M.reloadWith then M.reloadWith(function() be:reloadCollision() end) else be:reloadCollision() end
  S.colDirty, S.colUrgent = false, false
  if M.COL_AHEAD_M > 0 then         -- (updateColsAhead: which cells the physics has)
    S.col.hurry, S.col.phys = false, {}
    S.colUrgent = M.colsPending()   -- (a rebuild in a hurry: the rest of the cells asks for its own)
    for k in pairs(S.col.live) do S.col.phys[k] = true end
  end
  return clock() - t0
end

-- Is the collision at (x, y) all there: no cell of the level holds that place, or its cell is in the physics?
function M.solidAt(x, y)
  local C, o = S and S.col, S and S.cfg.origin
  if not C or not C.size then return S ~= nil end
  local a, b = math.floor((x - o[1]) / C.size), math.floor((y - o[2]) / C.size)
  if not C.has[nk(a, b)] then return true end
  return (C.phys or C.live)[a .. '_' .. b] ~= nil
end

-- Is the pending rebuild for the collision cells (not only props or trees, which may wait for the next one)?
function M.colUrgent() return S and S.colUrgent end

-- Collision cells: the car at (x, y). Deletes the cells beyond colRadius of its cell (with COL_HYST_M of hysteresis)
-- and queues the missing ones for stepCols. Returns true when the set changed.
function M.updateCols(x, y, force)
  local C = S.col
  if not C.size then return false end
  if M.COL_AHEAD_M > 0 and C.R >= 0 then return M.updateColsAhead(x, y, force) end
  local cfg = S.cfg
  local i, j = math.floor((x - cfg.origin[1]) / C.size), math.floor((y - cfg.origin[2]) / C.size)
  local c = C.cell                  -- the centre of the cells made (the car's cell when they were chosen)
  if c and not force then
    local L = M.COL_LAZY
    if math.abs(i - c[1]) <= L and math.abs(j - c[2]) <= L then return false end
    local x0, y0 = cfg.origin[1] + (c[1] - L) * C.size, cfg.origin[2] + (c[2] - L) * C.size
    local span = (2 * L + 1) * C.size
    local h = M.COL_HYST_M
    if x >= x0 - h and x < x0 + span + h and y >= y0 - h and y < y0 + span + h then return false end
  end
  C.cell = { i, j }
  S.colXY = { x, y }
  local R = C.R
  local want = {}
  if R >= 0 then
    for b = j - R, j + R do
      for a = i - R, i + R do
        local k = C.has[nk(a, b)] and a .. '_' .. b
        if k and files.near(files.serving() and files.colTile(a, b, C.size) or k) then want[k] = { a, b } end
      end
    end
  end
  return M._setCols(want, i, j)
end

-- The points of the road the car is on (way.lua), or nil. An error is logged once and turns it off.
local way
function M.roadAhead(x, y, dir)
  if way == false then return nil end
  local ok, res = pcall(function()
    way = way or require('ticino/way')
    return require('ticino/minimap').ready() and way.along(x, y, dir[1], dir[2], M.COL_ROAD_M, M.COL_BRANCH_M) or nil
  end)
  if ok then return res end
  way = false
  log('W', 'ticino', 'collision cells along the road off: ' .. tostring(res))
end

-- COL_AHEAD_M: the cells the car needs now, and when one of them is missing those along its way (see the field)
function M.updateColsAhead(x, y, force)
  local C, cfg = S.col, S.cfg
  local ox, oy, size = cfg.origin[1], cfg.origin[2], C.size
  S.colXY = { x, y }                -- (every time: refresh() asks again for the cells of this place)
  local last = C.lastXY
  if last and not force and (x - last[1]) ^ 2 + (y - last[2]) ^ 2 < 4 then return false end   -- (2 m)
  C.lastXY = { x, y }
  -- the way the car goes: from its place at least 6 m back (nothing after a jump)
  local tr = C.trail
  if not tr then C.trail = { x, y }
  else
    local dx, dy = x - tr[1], y - tr[2]
    local d = math.sqrt(dx * dx + dy * dy)
    if d > 150 then C.trail, C.way = { x, y }, nil
    elseif d >= 6 then C.trail, C.way = { x, y }, { dx / d, dy / d } end
  end
  -- adds to set the cells with collision within r of (px, py)
  local function within(set, px, py, r)
    for b = math.floor((py - r - oy) / size), math.floor((py + r - oy) / size) do
      for a = math.floor((px - r - ox) / size), math.floor((px + r - ox) / size) do
        if C.has[nk(a, b)] then
          local x0, y0 = ox + a * size, oy + b * size
          local ex, ey = math.max(x0 - px, 0, px - x0 - size), math.max(y0 - py, 0, py - y0 - size)
          local k = a .. '_' .. b
          if ex * ex + ey * ey < r * r and not set[k]
            and files.near(files.serving() and files.colTile(a, b, size) or k) then
            set[k] = { a, b }
          end
        end
      end
    end
  end
  local want, missing = {}, force or not C.want
  within(want, x, y, M.COL_NEED_M)
  for k in pairs(want) do
    if not missing and not C.want[k] then missing = true end
  end
  -- a cell near the car is made and not in the physics yet, and no other near one is still to make: rebuild now
  local near, made = {}, false
  local hurry = M.COL_HURRY_M
  if M.COL_HURRY_S > 0 and M.speed then hurry = math.min(hurry, math.max(12, M.speed * M.COL_HURRY_S)) end
  within(near, x, y, hurry)
  for k in pairs(near) do
    if C.want and C.want[k] then
      if not C.live[k] then made = false; break end
      if not (C.phys and C.phys[k]) then made = true end
    end
  end
  C.hurry = made and S.colDirty or false
  if not missing then return false end
  local road = M.COL_ROAD_M > 0 and C.way and M.roadAhead(x, y, C.way)
  if road then
    local lx, ly = x, y
    for n = 1, #road, 2 do
      local px, py = road[n], road[n + 1]
      if (px - lx) ^ 2 + (py - ly) ^ 2 >= size * size / 16 or n == #road - 1 then
        within(want, px, py, M.COL_SIDE_M)
        lx, ly = px, py
      end
    end
  elseif C.way then
    for s = size / 4, M.COL_AHEAD_M, size / 4 do within(want, x + C.way[1] * s, y + C.way[2] * s, M.COL_SIDE_M) end
  end
  -- the bridges and tunnels of the traffic cars near the player (traffic.lua): made with the player's own cells, they
  -- never ask for a rebuild of their own
  if M.extraCols then
    local ok, pts = pcall(M.extraCols)
    for _, p in ipairs(ok and pts or {}) do within(want, p[1], p[2], 4) end
  end
  local i, j = math.floor((x - ox) / size), math.floor((y - oy) / size)
  C.cell = { i, j }
  return M._setCols(want, i, j)
end

-- Would a car find the collision of (x, y) there? true too where the cell has none at all (the terrain is the ground).
function M.colSolid(x, y)
  local C = S and S.col
  if not C then return true end
  local a, b = math.floor((x - S.cfg.origin[1]) / C.size), math.floor((y - S.cfg.origin[2]) / C.size)
  return not C.has[nk(a, b)] or (C.phys and C.phys[a .. '_' .. b]) and true or false
end

-- The set of collision cells becomes want (key -> { a, b }), the car being in cell (i, j): the others are deleted, the
-- missing ones queued for stepCols. Returns true when the set changed.
function M._setCols(want, i, j)
  local C = S.col
  local changed = false
  S.colUrgent = true                -- the cells round the car changed: their rebuild is not to wait
  for k, ids in pairs(C.live) do
    if not want[k] then
      for _, id in ipairs(ids) do delete(id) end
      C.deleted = (C.deleted or 0) + #ids
      C.live[k] = nil
      C.tris = (C.tris or 0) - ((C.liveTris or {})[k] or 0)
      if C.liveTris then C.liveTris[k] = nil end
      changed = true
    end
  end
  -- the queue: the wanted cells not made yet, the car's own cell first; a cell half made is finished first (stepCols) and
  -- must not be in the queue too: until 2026-12-23 it was, and was made twice, and the first set of its pieces stayed in the
  -- physics for good, in every later rebuild (Lugano: 42 ms at the end of a lap)
  local q = {}
  if C.job and not want[C.job.key] then
    -- a half made cell no longer wanted: its pieces go too (they stayed in the scene before, and the cell made
    -- again later registered the same names: 56 "SimNameDictionary::insert" warnings in laptop run 3)
    for _, id in ipairs(C.job.ids) do delete(id) end
    C.tris = (C.tris or 0) - (C.job.tris or 0)
    C.job = nil
  end
  local order = {}
  for k, ab in pairs(want) do
    if not C.live[k] and not (C.job and C.job.key == k) then
      local d = 0                     -- (cells along the way: by the distance from the car, there are several to a ring)
      if M.COL_AHEAD_M > 0 and S.colXY then
        local ox, oy, size = S.cfg.origin[1], S.cfg.origin[2], C.size
        d = (ox + (ab[1] + 0.5) * size - S.colXY[1]) ^ 2 + (oy + (ab[2] + 0.5) * size - S.colXY[2]) ^ 2
      end
      order[#order + 1] = { k, math.max(math.abs(ab[1] - i), math.abs(ab[2] - j)), d }
    end
  end
  -- the key last: pairs() gives another order in every session, and equal cells came in any order
  table.sort(order, function(a, b)
    if a[2] ~= b[2] then return a[2] < b[2] end
    if a[3] ~= b[3] then return a[3] < b[3] end
    return a[1] < b[1]
  end)
  for _, o in ipairs(order) do q[#q + 1] = o[1] end
  C.queue, C.want = q, want
  if #order > 0 then changed = true end
  if changed then S.colDirty = true end
  return changed
end

-- One collision piece of a cell file (collision.py: TCC1, TCC2) as a ProceduralMesh, not drawn
local hasFfi, ffi = pcall(require, 'ffi')
-- The next piece of the job read into the tables createMesh takes: { ground type, vertices, faces, triangles }
local function decodePiece(C, job)
  local s, i = job.data, job.pos
  local gt, nv, nt = s:byte(i), s:byte(i + 1) + 256 * s:byte(i + 2), s:byte(i + 3) + 256 * s:byte(i + 4)
  i = i + 5
  local off, verts, fv, faces = M.COL_XY_OFF_CM, {}, {}, {}
  local u = nil
  if hasFfi and not C.noFfi then
    -- the u16 numbers of the piece copied into a buffer (little endian, as on every PC the game runs on). Casting the
    -- Lua string itself failed in game for one cell ("arithmetic on a string value", laptop run 1, 2026-10-26):
    -- any failure here falls back to the byte path for the rest of the session.
    local okF, buf = pcall(function()
      local n = 6 * nv + 6 * nt
      local b = ffi.new('uint16_t[?]', 3 * nv + 3 * nt)
      ffi.copy(b, s:sub(i, i + n - 1), n)
      return b
    end)
    if okF then u = buf
    else
      C.noFfi = true
      log('W', 'ticino', 'collision cells: ffi decode off (' .. tostring(buf) .. '), type of data ' .. type(s))
    end
  end
  if u then
    for k = 0, nv - 1 do
      verts[k + 1] = { x = (u[3 * k] - off) * 0.01, y = (u[3 * k + 1] - off) * 0.01, z = u[3 * k + 2] * 0.01 }
      fv[k + 1] = { v = k, n = 0, u = 0 }
    end
    -- indexed, not u + 3 * nv: a uint16_t[?] array is no pointer ("bad argument #1 to '__add' (invalid C type)" for
    -- every piece in laptop run 2, so no cell had any collision)
    local w = 3 * nv
    for k = 0, nt * 3 - 1 do faces[k + 1] = fv[u[w + k] + 1] end
    i = i + 6 * nv + 6 * nt
  else
    for k = 1, nv do
      local a, b, c2, d, e, f = s:byte(i, i + 5)
      verts[k] = { x = (a + 256 * b - off) * 0.01, y = (c2 + 256 * d - off) * 0.01, z = (e + 256 * f) * 0.01 }
      fv[k] = { v = k - 1, n = 0, u = 0 }
      i = i + 6
    end
    for k = 1, nt * 3 do
      local a, b = s:byte(i, i + 1)
      faces[k] = fv[a + 256 * b + 1]
      i = i + 2
    end
  end
  job.pos = i
  return { gt, verts, faces, nt }
end

local function colPiece(C, job)
  local d = job.ready or decodePiece(C, job)
  job.ready = nil
  local gt, verts, faces, nt = d[1] % 32, d[2], d[3], d[4]
  local lift = math.floor(d[1] / 32) * 327.68          -- (TCC2: a piece high over the cell's lowest ones)
  local o = createObject('ProceduralMesh')
  if not o then return nil end
  job.n = job.n + 1
  o:registerObject('tc_col_' .. job.key .. '_' .. job.n)
  o.canSave = false
  S.group:addObject(o.obj or o)
  o:createMesh({ { { verts = verts, normals = { { x = 0, y = 0, z = 1 } }, uvs = { { u = 0, v = 0 } }, faces = faces,
                     material = 'tc_col_' .. string.lower(C.types[gt + 1] or 'default') } } })
  o:setPosition(vec3(job.x0, job.y0, job.z0 + lift))
  -- not drawn: collision only (EarthNG: setRenderEnabled(false) keeps the collision, setHidden drops it)
  if not pcall(function() o:setRenderEnabled(false) end) then C.noRenderOff = true end
  C.tris = (C.tris or 0) + nt         -- live triangles of the cells (made minus deleted)
  job.tris = (job.tris or 0) + nt
  return o:getID()
end

-- Make queued collision cells for at most budgetMs (nil: all); one ProceduralMesh piece at a time. A finished cell
-- marks the collision dirty. Returns true when nothing is queued any more.
-- The first cell of the queue read into C.job; false when the queue is empty
local function openCell(C)
  local k = table.remove(C.queue or {}, 1)
  if not k then return false end
  local ab = not C.live[k] and C.want and C.want[k]
  local data = ab and readFile(files.map(string.format(M.COL_FILE, S.level, ab[1], ab[2])))
  if data and (data:sub(1, 4) == 'TCC1' or data:sub(1, 4) == 'TCC2') then
    local b1, b2, b3, b4 = data:byte(5, 8)
    local z0 = b1 + 256 * b2 + 65536 * b3 + 16777216 * b4
    if z0 >= 2147483648 then z0 = z0 - 4294967296 end
    local cfg = S.cfg
    C.job = { key = k, data = data, pos = 11, left = data:byte(9) + 256 * data:byte(10), n = 0, ids = {},
              x0 = cfg.origin[1] + ab[1] * C.size, y0 = cfg.origin[2] + ab[2] * C.size, z0 = z0 * 0.01 }
  elseif ab then
    log('W', 'ticino', 'collision cell not readable: ' .. k)
  end
  return true
end

-- COL_PREPARE: a frame that waits for the gate reads the next cell or piece (nothing in the scene changes): the gated frame
-- only makes it. One piece ahead. pcall: a piece that cannot be read is colPiece's to report.
function M.prepareCols()
  local C = S.col
  if not M.COL_PREPARE or not C then return end
  if not C.job then openCell(C); return end
  local job = C.job
  if job.left > 0 and not job.ready then
    local pos = job.pos
    local ok, d = pcall(decodePiece, C, job)
    if ok then job.ready = d else job.pos = pos end
  end
end

function M.stepCols(clock, budgetMs)
  local C = S.col
  local t0 = clock()
  while true do
    if not C.job and not openCell(C) then return true end
    local job = C.job
    if job then
      if job.left > 0 then
        local ok, id = pcall(colPiece, C, job)
        job.left = job.left - 1
        if ok and id then job.ids[#job.ids + 1] = id
        else
          job.left = 0                 -- the read position is lost: the rest of the cell would be garbage
          C.failed = (C.failed or 0) + 1
          if C.failed <= 10 or C.failed % 100 == 0 then
            log('W', 'ticino', 'collision piece not made (' .. C.failed .. ' so far): ' .. job.key .. ' ' .. tostring(id))
          end
        end
      end
      if job.left <= 0 then
        C.live[job.key] = job.ids
        C.liveTris = C.liveTris or {}
        C.liveTris[job.key] = job.tris or 0
        C.job = nil
        S.colDirty = true
      end
    end
    if budgetMs and clock() - t0 > budgetMs then return C.job == nil and #(C.queue or {}) == 0 end
  end
end

function M.colsPending()
  local C = S and S.col
  return C and not C.hurry and (C.job ~= nil or #(C.queue or {}) > 0) or false
end

-- Collision cells round the car: radius in cells (-1: none), for tests.
function M.setColRadius(r)
  S.col.R = r
  local c = S.col.cell
  if not c then return false end
  local cfg = S.cfg
  return M.updateCols(cfg.origin[1] + (c[1] + 0.5) * S.col.size, cfg.origin[2] + (c[2] + 0.5) * S.col.size, true)
end

function M.colDirty() return S and S.colDirty end
-- The near cells are made and the car is about to need them: their rebuild waits for nothing else
function M.colHurry() return S ~= nil and S.col ~= nil and S.col.hurry or false end
function M.markColDirty() if S then S.colDirty = true end end
function M.colCell() return S and S.col.cell end
function M._colLive() return S and S.col.live or {} end      -- (tests: the cells that are made)

-- Far ground. Without far levels (stream.json farLod, farlod.py): the far tiles within farRadius of (cx, cy), deleted
-- 2 beyond it. With them (FAR_LOD): a quadtree as BeamNG.Earth's far field (farfield.lua, MIT licence): a level k tile
-- (2^k far tiles a side, k = 2..5) is split while it is within LOD_D[k] far tiles of the car's tile, a level 2 tile
-- straight into its 16 far tiles; so the far tiles reach about as far as farRadius and the coarse ones the whole map,
-- ~150 tiles a level. A tile no longer wanted stays until every wanted tile over its square is made, and the new
-- tiles over a square still covered by an old one are made hidden and shown in the frame the old one goes: never a
-- hole, never two layers drawn (dropCovered). The far tiles inside the terrain window are hidden (window origin wcx,
-- wcy in tiles, n tiles a side); the coarse ones never reach it (LOD_D[2] >= the window's reach).
M.FAR_LOD = true            -- use the far levels when the base has them
M.FARLOD_FILE = '/levels/%s/farlod/l%d_%d_%d.cdae'
M.FARLOD_INDEX = '/levels/%s/farlod/farlod.json'
M.LOD_D2 = nil              -- far tiles from the car's tile within which a level 2 tile is split (nil: farRadius - 2)
M.LOD_GROW = 2.0            -- LOD_D[k + 1] = LOD_D[k] * this (a fixed number of tiles per level's ring)
M.DROP_EVERY_MS = 100       -- how often the old tiles are checked for being covered

local function lodSetup()
  if S.lod ~= nil then return S.lod end
  S.lod = false
  if not M.FAR_LOD then return false end
  local idx = S.cfg.farLod
  if type(idx) ~= 'table' then
    local text = readFile(string.format(M.FARLOD_INDEX, S.level))
    local ok, t = pcall(jsonDecode, text or '')
    idx = ok and type(t) == 'table' and t or nil
  end
  if not idx then return false end
  local L = { has = {}, levels = {}, size = {}, D = {} }
  for ks, keys in pairs(idx) do
    local k = tonumber(ks)
    if k and k >= 2 and type(keys) == 'table' then
      L.has[k] = {}
      for _, key in ipairs(keys) do L.has[k][key] = true end
      L.levels[#L.levels + 1] = k
      L.size[k] = 2 ^ k
    end
  end
  table.sort(L.levels)
  if #L.levels == 0 or L.levels[1] ~= 2 then return false end
  for i = 2, #L.levels do if L.levels[i] ~= L.levels[i - 1] + 1 then return false end end
  L.top = L.levels[#L.levels]
  local d2 = M.LOD_D2 or math.max(7, (S.cfg.farRadius or 16) - 2)
  for _, k in ipairs(L.levels) do L.D[k] = math.floor(d2 * M.LOD_GROW ^ (k - 2) + 0.5) end
  S.lod = L
  log('I', 'ticino', string.format('far levels %d..%d: split within %d / %d / %d / %d far tiles', L.levels[1], L.top,
    L.D[2] or -1, L.D[3] or -1, L.D[4] or -1, L.D[5] or -1))
  return L
end

local function parse2(key)
  local a, b = key:match('^(%-?%d+)_(%-?%d+)$')
  return tonumber(a), tonumber(b)
end

-- the square of a far entry in far tiles: x0, y0, x1, y1 (inclusive)
local function farSquare(f)
  if f.k == 0 then return f.cx, f.cy, f.cx, f.cy end
  local s = S.lod.size[f.k]
  return f.cx * s, f.cy * s, f.cx * s + s - 1, f.cy * s + s - 1
end

function M._farOverlaps(a, b)
  local ax0, ay0, ax1, ay1 = farSquare(a)
  local bx0, by0, bx1, by1 = farSquare(b)
  return ax0 <= bx1 and bx0 <= ax1 and ay0 <= by1 and by0 <= ay1
end

local function sqDist(cx, cy, x0, y0, x1, y1)
  return math.max(math.max(0, x0 - cx, cx - x1), math.max(0, y0 - cy, cy - y1))
end

-- the wanted far entries round the car's tile: key -> { key, k, cx, cy, d } (k 0: a far tile)
local function lodWant(cx, cy)
  local L, want = S.lod, {}
  local function visit(k, i, j)
    local s = L.size[k]
    local x0, y0 = i * s, j * s
    local d = sqDist(cx, cy, x0, y0, x0 + s - 1, y0 + s - 1)
    if d <= L.D[k] then
      if k > 2 then
        local h = L.has[k - 1]
        for jj = 2 * j, 2 * j + 1 do
          for ii = 2 * i, 2 * i + 1 do
            if h[ii .. '_' .. jj] then visit(k - 1, ii, jj) end
          end
        end
      else
        for ty = y0, y0 + s - 1 do
          for tx = x0, x0 + s - 1 do
            if S.farHas[nk(tx, ty)] then
              local key = tx .. '_' .. ty
              want[key] = { key, 0, tx, ty, math.max(math.abs(tx - cx), math.abs(ty - cy)) }
            end
          end
        end
      end
    else
      local key = 'l' .. k .. '_' .. i .. '_' .. j
      want[key] = { key, k, i, j, d }
    end
  end
  for key in pairs(L.has[L.top]) do
    local i, j = parse2(key)
    visit(L.top, i, j)
  end
  return want
end

local function farApplyHidden(f)
  local h = (f.win or f.pend) and true or false
  if h ~= f.hidden then
    local o = scenetree.findObjectById(f.id)
    if o then o:setHidden(h) end
    f.hidden = h
  end
end

local function inWin(f, w) return f.cx >= w[1] and f.cx < w[1] + w[3] and f.cy >= w[2] and f.cy < w[2] + w[3] end

-- After a jump no old entry stands over the new place (or only a coarse one that the terrain window hides, with all the
-- new tiles over it hidden till its whole square was made: sky through the hill above Bellinzona for half a minute, PC
-- 2026-12-26). Such old ones go at once, and every level 2 square with missing far tiles and nothing over it gets its
-- level 2 tile first, as a cover that goes like an old entry (dropCovered). q: the queue, whose entries get their
-- order in [6]: the covers, the far tiles by the window (no cover may stand there), the coarse tiles, the rest.
-- Returns the number deleted.
M.FAR_COVERS = true
local function farCovers(q)
  local deleted, L, w = 0, S.lod, S.farWin
  for key, f in pairs(S.farDoomed) do
    if f.k > 0 and f.win then
      delete(f.id)
      S.farDoomed[key], S.farLive[key] = nil, nil
      deleted = deleted + 1
    end
  end
  for _, f in pairs(S.farLive) do           -- (new ones that waited hidden for them)
    if f.pend then
      local still = false
      for _, d in pairs(S.farDoomed) do if M._farOverlaps(f, d) then still = true; break end end
      if not still then f.pend = nil; farApplyHidden(f) end
    end
  end
  local s = L.size[2]
  local bare = {}                           -- level 2 squares with far tiles to make: true, or false when something stands there
  for _, e in ipairs(q) do
    if e[2] == 0 then bare[math.floor(e[3] / s) .. '_' .. math.floor(e[4] / s)] = true end
  end
  if next(bare) == nil then return deleted end
  local tiles = {}                          -- ... in which a far tile stands already
  for _, f in pairs(S.farLive) do
    if f.k == 0 then tiles[math.floor(f.cx / s) .. '_' .. math.floor(f.cy / s)] = true end
  end
  local covers = {}
  for sq in pairs(bare) do
    local i, j = parse2(sq)
    local under = false
    for _, k in ipairs(L.levels) do
      local n = 2 ^ (k - 2)
      if S.farLive['l' .. k .. '_' .. math.floor(i / n) .. '_' .. math.floor(j / n)] then under = true; break end
    end
    if under then bare[sq] = false          -- a coarse one stands there: no hurry
    elseif not tiles[sq] and L.has[2][sq] then
      local x0, y0, x1, y1 = i * s, j * s, i * s + s - 1, j * s + s - 1
      local win, part
      if M.farCover then win, part = M.farCover(x0, y0, x1, y1)
      elseif w then win = x0 < w[1] + w[3] and w[1] <= x1 and y0 < w[2] + w[3] and w[2] <= y1 end
      if not (win or part) then
        bare[sq] = false
        covers[#covers + 1] = { 'l2_' .. sq, 2, i, j, sqDist(S.farArgs[1], S.farArgs[2], x0, y0, x1, y1), 0 }
      end
    end
  end
  if #covers == 0 then return deleted end   -- (driving: nearest first, as ever)
  for _, e in ipairs(q) do
    if e[2] > 0 then e[6] = 2
    elseif not bare[math.floor(e[3] / s) .. '_' .. math.floor(e[4] / s)] then e[6] = 3
    else e[6] = 1
      if not M.farCover and w and inWin({ cx = e[3], cy = e[4] }, w) then e[6] = 3 end   -- (under the terrain)
    end
  end
  for _, e in ipairs(covers) do q[#q + 1] = e end
  return deleted
end

-- The far ground wanted round the car's tile: what goes, what is queued, what the terrain window hides. Returns the
-- number deleted.
local function updateFarGround(cx, cy)
  local deleted = 0
  S.farSame = true
  local want = {}
  if lodSetup() then
    want = lodWant(cx, cy)
    S.farWant = want
    S.farDoomed = {}
    for key, f in pairs(S.farLive) do
      if not want[key] then S.farDoomed[key] = f end
    end
    S.dropAt = nil
  else
    local R = S.cfg.farRadius or 16
    for key, f in pairs(S.farLive) do
      if math.max(math.abs(f.cx - cx), math.abs(f.cy - cy)) > R + 2 then
        delete(f.id)
        S.farLive[key] = nil
        deleted = deleted + 1
      end
    end
    for ty = cy - R, cy + R do
      for tx = cx - R, cx + R do
        if S.farHas[nk(tx, ty)] then local key = tx .. '_' .. ty; want[key] = { key, 0, tx, ty, math.max(math.abs(tx - cx), math.abs(ty - cy)) } end
      end
    end
  end
  -- the missing ones, nearest first; made a few a frame by stepFar (a first-time far shape is converted by the game:
  -- making all 1,000 at once took 7.8 s at the first jump)
  local q = {}
  for key, w in pairs(want) do
    if not S.farLive[key] and (w[2] > 0 or S.farFine or files.far(key)) then q[#q + 1] = w end
  end
  for _, f in pairs(S.farLive) do M._farHide(f) end
  if S.lod and M.FAR_COVERS then deleted = deleted + farCovers(q) end
  -- (w[6]: the order after a jump, farCovers; nil: nearest first)
  table.sort(q, function(a, b)
    local ca, cb = a[6] or 0, b[6] or 0
    if ca ~= cb then return ca < cb end
    if a[5] ~= b[5] then return a[5] < b[5] end
    return a[1] < b[1]
  end)
  S.farQueue, S.farPos = q, 1
  return deleted
end

function M.updateFar(cx, cy, wcx, wcy, n)
  if S.split and splitFar(cx, cy, wcx, wcy, n) then return 0 end
  finishSplit()
  local was = S.farArgs
  S.farArgs = { cx, cy, wcx, wcy, n }
  if S.farNext and S.farNext[1] == wcx and S.farNext[2] == wcy then S.farNext = nil end   -- (the window came)
  S.farWin = { wcx, wcy, n }
  -- the window moved and the car is still in its tile: everything wanted stays (not in refresh, whose window is the same)
  if M.FAR_ONCE and was and was[1] == cx and was[2] == cy and (was[3] ~= wcx or was[4] ~= wcy)
    and S.farSame and S.ft.cell and S.ft.cell[1] == cx and S.ft.cell[2] == cy then
    for _, f in pairs(S.farLive) do M._farHide(f) end
    return 0
  end
  local deleted = updateFarGround(cx, cy)
  local bld = S.bldFor
  S.bldFor = nil
  if not (M.FAR_ONCE and bld and bld[1] == cx and bld[2] == cy) then deleted = deleted + M.updateFarBld(cx, cy) end
  return deleted + M.updateFarTrees(cx, cy)
end

-- The terrain pieces (terpieces.lua) set farCover(x0, y0, x1, y1): is the square of far tiles under drawn terrain, and is
-- a far tile under it in part (then it is drawn FAR_SINK_M lower: its 12 m squares would stick out of the real ground;
-- as BeamNG.Earth's sunk ring at its block's edge)? nil: the terrain window says it.
M.farCover = nil
M.FAR_SINK_M = 2.5


-- The window is about to move to w = { cx, cy, n } (cells): from now to the next updateFar only the far tiles under
-- BOTH windows stay hidden (nil: forget it, a jump), so none has to be shown or hidden in the frame of the swap (stream.FAR_APART).
function M.farBefore(w)
  if not S or not S.farWin then return end
  S.farNext = w
  if w then M.refreshFarHide() end
end

function M._farHide(f)
  local w = S.farWin
  if not w then return end
  if M.farCover then
    local sink
    f.win, sink = M.farCover(farSquare(f))
    if sink ~= (f.sunk or false) then
      f.sunk = sink
      local o, tm = scenetree.findObjectById(f.id), S.cfg.cell * S.cfg.square
      if o then o:setPosition(vec3(S.cfg.origin[1] + f.cx * tm, S.cfg.origin[2] + f.cy * tm, sink and -M.FAR_SINK_M or 0)) end
    end
  elseif f.k == 0 then
    f.win = inWin(f, w) and (not S.farNext or inWin(f, S.farNext)) or false
  else
    -- a coarse tile is never wanted over the window, but an old one (a jump) may still be there: hidden under the
    -- terrain, or both would be drawn
    local x0, y0, x1, y1 = farSquare(f)
    f.win = x0 < w[1] + w[3] and w[1] <= x1 and y0 < w[2] + w[3] and w[2] <= y1 or false
  end
  farApplyHidden(f)
end

-- The tiles under drawn terrain changed (a terrain piece placed)
function M.refreshFarHide()
  if not S then return end
  for _, f in pairs(S.farLive or {}) do M._farHide(f) end
end

-- Is every wanted entry over the square of f made (or with no file at all)?
local function covered(f)
  local want, live, L = S.farWant or {}, S.farLive, S.lod
  local x0, y0, x1, y1 = farSquare(f)
  -- a coarser wanted tile over it
  for _, k in ipairs(L.levels) do
    if k > f.k then
      local s = L.size[k]
      local key = 'l' .. k .. '_' .. math.floor(x0 / s) .. '_' .. math.floor(y0 / s)
      if want[key] then return live[key] ~= nil end
    end
  end
  -- finer wanted tiles inside it
  local function inner(k, i, j)
    if k == 0 then
      local key = i .. '_' .. j
      if want[key] and not live[key] then return false end
      return true
    end
    local key = 'l' .. k .. '_' .. i .. '_' .. j
    if want[key] then return live[key] ~= nil end
    if not L.has[k][i .. '_' .. j] then return true end
    if k > 2 then
      for jj = 2 * j, 2 * j + 1 do
        for ii = 2 * i, 2 * i + 1 do
          if not inner(k - 1, ii, jj) then return false end
        end
      end
    else
      local s = L.size[2]
      for ty = j * s, j * s + s - 1 do
        for tx = i * s, i * s + s - 1 do
          if not inner(0, tx, ty) then return false end
        end
      end
    end
    return true
  end
  if f.k == 0 then return true end      -- a far tile no coarser tile is wanted over: beyond the map's levels
  if f.k > 2 then
    for jj = 2 * f.cy, 2 * f.cy + 1 do
      for ii = 2 * f.cx, 2 * f.cx + 1 do
        if not inner(f.k - 1, ii, jj) then return false end
      end
    end
  else
    for ty = y0, y1 do
      for tx = x0, x1 do
        if not inner(0, tx, ty) then return false end
      end
    end
  end
  return true
end

local overlaps = M._farOverlaps

-- The old far entries that are covered go, and the new ones they hid are shown, in the same frame. Returns the number
-- deleted. clock/force: at most every DROP_EVERY_MS unless force.
function M.dropCovered(clock, force)
  if not (S and S.lod and S.farDoomed) then return 0 end
  local now = clock and clock() or 0
  if not force and S.dropAt and now - S.dropAt < M.DROP_EVERY_MS then return 0 end
  S.dropAt = now
  local gone, left = {}, false
  for key, f in pairs(S.farDoomed) do
    if S.farLive[key] ~= f then S.farDoomed[key] = nil
    elseif covered(f) then gone[#gone + 1] = key
    else left = true end
  end
  for _, key in ipairs(gone) do
    local f = S.farDoomed[key]
    S.farDoomed[key] = nil
    S.farLive[key] = nil
    delete(f.id)
  end
  -- the hidden new ones that no old entry overlaps any more
  for _, f in pairs(S.farLive) do
    if f.pend then
      local still = false
      if left then
        for _, d in pairs(S.farDoomed) do
          if overlaps(f, d) then still = true; break end
        end
      end
      if not still then f.pend = nil; farApplyHidden(f) end
    end
  end
  S.stats.farDropped = (S.stats.farDropped or 0) + #gone
  return #gone
end

-- Make queued far entries for at most budgetMs; returns the number made.
function M.stepFar(clock, budgetMs, groundOnly)   -- groundOnly: no far houses or trees (a split burst's part)
  local t0, made = clock(), 0
  local q = S.farQueue
  while S.farPos <= #q and not (budgetMs and budgetMs <= 0) do
    local w = q[S.farPos]
    S.farPos = S.farPos + 1
    local key, k, tx, ty = w[1], w[2], w[3], w[4]
    if not S.farLive[key] then
      local ts = clock()
      local cfg = S.cfg
      local tm = cfg.cell * cfg.square
      local s = k == 0 and 1 or S.lod.size[k]
      -- a new entry over a square an old one still covers is made hidden (shown by dropCovered)
      local f = { cx = tx, cy = ty, k = k, hidden = false, win = false }
      local pend = false
      if S.farDoomed then
        for _, d in pairs(S.farDoomed) do
          if overlaps(f, d) then pend = true; break end
        end
      end
      local o = createObject('TSStatic')
      local shape = k == 0 and (S.farFine and string.format(S.farFine, S.level, tx, ty)
          or files.map(string.format(M.FAR_SHAPE, S.level, tx, ty)))
        or string.format(M.FARLOD_FILE, S.level, k, tx, ty)
      o:setField('shapeName', 0, shape)
      seen(shape)
      o:setField('collisionType', 0, 'None')
      o:setField('decalType', 0, 'None')
      o:setField('dynamic', 0, (wantDynamic() or M.FAR_DYNAMIC) and 'true' or 'false')
      o.canSave = false
      o:setPosition(vec3(cfg.origin[1] + tx * s * tm, cfg.origin[2] + ty * s * tm, 0))
      if pend then o:setHidden(true) end
      o:registerObject('')
      S.group:addObject(o)
      if not M.FAR_DYNAMIC then fresh(o:getID()) end
      f.id, f.hidden, f.pend = o:getID(), pend, pend or nil
      S.farLive[key] = f
      if S.farDoomed and S.farWant and not S.farWant[key] then S.farDoomed[key] = f end   -- a cover (farCovers)
      M._farHide(f)
      made = made + 1
      S.stats.farMade = (S.stats.farMade or 0) + 1
      local dts = clock() - ts
      if dts > M.SLOW_SPAWN_MS then log('W', 'ticino', string.format('slow far tile %.0f ms: %s', dts, key)) end
    end
    if budgetMs and clock() - t0 > budgetMs then break end
  end
  if made > 0 and S.lod then M.dropCovered(clock, S.farPos > #q) end
  -- the far houses before the far trees (the inner ones fill the town round the car while its houses come); each
  -- set gets at least its <P>_MIN_MS of every call: behind a far ground queue that kept its whole budget the far trees
  -- never came (PC 2026-11-01, treeKm 15 and 0 gave the same picture). The minimum is given only to a set whose turn it
  -- is (every other call): a minimum on every call made one more shape after the budget each, and bursts took 66-79
  -- ms of Lua instead of 20 (PC flights of 00e48dc)
  if groundOnly then return made end
  S.farTurn = ((S.farTurn or 0) + 1) % 2
  local function share(minMs, turn)
    if not budgetMs then return nil end
    local rest = budgetMs - (clock() - t0)
    if S.farTurn == turn then return math.max(minMs, rest) end
    return rest
  end
  local b = share(M.FAR_BLD_MIN_MS, 0)
  if not b or b > 0 then made = made + M.stepFarBld(clock, b) end
  b = share(M.FAR_TREES_MIN_MS, 1)
  if not b or b > 0 then made = made + M.stepFarTrees(clock, b) end
  return made
end

-- ------------------------------------------------------------------ far sets: far trees, far buildings
-- What stands beyond the streamed things, as render-only TSStatics with no collision made a few a frame with the far
-- ground: the woods beyond the Forest (fartrees.py; no Forest is touched, so none of the ~200 ms Forest frames: michi
-- 2026-11-01, "non puoi anche aumentare la distanza degli alberi?", then "gli alberi devono vedersi sempre come anche
-- le case") and the houses beyond the streamed buildings (farbld.py: the houses' own roofs with plain walls near, boxes
-- far; "ottimizza la mappa in modo che si possano fare riprese aeree comunque dettagliate").
-- Each set has two levels, in blocks of B x B tiles (1,536 m; stream.json farTrees2Tiles / farBld2Tiles):
--   fine   (<dir>/t_<x>_<y>.cdae, b_<x>_<y>.cdae: one per 384 m tile): every tile of the blocks within <P>_BLOCKS0 of
--          the car's block, except the tiles inside the set's inner radius <P>_INNER (the Forest's rings, stream.lua
--          sets forest.woods(); the streamed houses' radius);
--   coarse (<dir>/l2_<bx>_<by>.cdae, one per block): the blocks beyond, out to <P>_RADIUS tiles (settings "treeKm",
--          "bldKm").
--   coarser (<dir>/l<k>_<i>_<j>.cdae, k = 3..5, blocks of 2^k tiles: 3, 6 and 12 km; stream.json farBldL, the far
--          houses only, farbld.py LEVELS): a quadtree over the coarse blocks, as the far ground's: a level k block is
--          split into its four level k - 1 blocks while it is within <P>'s split distance of the car's tile (fsSplitD:
--          the far ground's LOD_D one level ahead, so a block stands only on the two far ground levels farbld.py fits
--          its boxes to), out to <P>_RADIUS (with these levels the view distance, stream.lua).
-- Whatever changes level stays until its cover is there (a coarser shape until the finer ones in it are made, a finer
-- one until the coarser one over it is made, a tile entering the inner radius until the real things are made there
-- (F.innerMade: forest.made, the tile's buildings in the queue), each at most <P>_HOLD_MS): no hole, at worst both for
-- a moment. A base without coarse tiles shows fine tiles out to min(radius, <P>_FINE_MAX).
-- The houses also the other way: a tile inside the inner radius whose streamed houses are not all made (after a jump,
-- behind a long queue, under a fast free camera) gets its far houses until they are (F.fill), and a streamed house
-- that leaves the radius goes only once the far houses of its tile (or block) are there (bldHold, the objects queue).
M.FAR_TREES_FILE = '/levels/%s/fartrees/t_%d_%d.cdae'
M.FAR_TREES2_FILE = '/levels/%s/fartrees/l2_%d_%d.cdae'
M.FAR_TREESL_FILE = '/levels/%s/fartrees/l%d_%d_%d.cdae'   -- coarser levels (k >= 3; none yet)
M.FAR_TREES_RADIUS = 40     -- tiles (Chebyshev) of far trees round the car's tile (settings "treeKm"); 0: none
M.FAR_TREES_BLOCKS0 = 2     -- blocks (Chebyshev) round the car's block with fine far trees
M.FAR_TREES_FINE_MAX = 12   -- tiles of fine far trees at most when the base has no coarse ones
M.FAR_TREES_INNER = 2       -- tiles that have the real Forest (stream.lua: forest.woods)
M.FAR_TREES_HOLD_MS = 20000
M.FAR_TREES_MIN_MS = 1     -- of every stepFar call, whatever the far ground took
M.forestMade = nil          -- function(key): true once the Forest shows tile key (stream.lua: forest.made)
M.FAR_BLD_FILE = '/levels/%s/farbld/b_%d_%d.cdae'
M.FAR_BLD2_FILE = '/levels/%s/farbld/l2_%d_%d.cdae'
M.FAR_BLDL_FILE = '/levels/%s/farbld/l%d_%d_%d.cdae'      -- coarser levels k = 3..5 (stream.json farBldL)
M.FAR_BLD_RADIUS = 40       -- tiles of far houses round the car's tile (settings "bldKm"); 0: none
M.FAR_BLD_BLOCKS0 = 2       -- blocks round the car's block with the fine far houses (their own roofs)
M.FAR_BLD_FINE_MAX = 12
M.FAR_BLD_INNER = 6         -- the streamed houses' radius (the r of the buildings group in the tiles; GROUP_R caps it)
M.FAR_BLD_HOLD_MS = 60000   -- a far tile over the car's town: counted from when the objects queue has nothing left to
                            -- make (a long queue after a jump takes minutes); a held streamed house: from its hold
M.FAR_BLD_GROUP = 'buildings'
M.FAR_BLD_MIN_MS = 1       -- of every stepFar call, whatever the far ground took

local function fp(F, name) return M[F.P .. name] end

-- The size in tiles of a level k shape of a far set: 1 for a fine tile (k 0), B x 2^(k - 2) for a block (k 2: B x B)
local function fsSize(F, k) if k == 0 then return 1 end return F.B * 2 ^ (k - 2) end

-- The indices at level k2 (> k) of the block over shape (k, i, j)
local function fsAnc(F, k, i, j, k2)
  local s = k == 0 and fsSize(F, k2) or 2 ^ (k2 - k)
  return math.floor(i / s), math.floor(j / s)
end

-- a far set of the base: the keys of its fine tiles, of its coarse blocks (B x B tiles) and of its coarser levels
-- (levels: { ["3"] = keys, ... }, blocks of B x 2^(k - 2) tiles, farbld.py LEVELS)
local function farSet(prefix, what, stat, keys, keys2, B, levels)
  local F = { P = prefix, what = what, stat = stat, B = B or 4, queue = {}, pos = 1, wait = {},
              hasK = { [0] = {}, [2] = {} }, liveK = { [0] = {}, [2] = {} }, queued = { [0] = {}, [2] = {} },
              ks = { 2 }, all = { 0, 2 }, top = 2 }
  for _, k in ipairs(keys or {}) do F.hasK[0][k] = true end
  for _, k in ipairs(keys2 or {}) do F.hasK[2][k] = true end
  local counts = {}
  for ks, lst in pairs(type(levels) == 'table' and levels or {}) do
    local k = tonumber(ks)
    if k and k >= 3 and k <= 12 and type(lst) == 'table' and #lst > 0 then
      F.hasK[k], F.liveK[k], F.queued[k] = {}, {}, {}
      for _, key in ipairs(lst) do F.hasK[k][key] = true end
      F.ks[#F.ks + 1] = k
      counts[#counts + 1] = string.format('level %d: %d', k, #lst)
    end
  end
  table.sort(F.ks)
  F.top = F.ks[#F.ks]
  -- (a level with no shape between 3 and the top one stays a level of the quadtree, empty: fsWant goes through
  -- every level down to 2)
  for k = 3, F.top - 1 do
    if not F.hasK[k] then
      F.hasK[k], F.liveK[k], F.queued[k] = {}, {}, {}
      F.ks[#F.ks + 1] = k
    end
  end
  table.sort(F.ks)
  F.all = { 0 }
  for _, k in ipairs(F.ks) do F.all[#F.all + 1] = k end
  F.has, F.live, F.has2, F.live2 = F.hasK[0], F.liveK[0], F.hasK[2], F.liveK[2]
  F.levels = F.top > 2
  F.two = next(F.has2) ~= nil or F.levels
  F.any = F.two or next(F.has) ~= nil
  log('I', 'ticino', string.format('%s in stream.json: %d tiles, %d coarse blocks%s', what, #(keys or {}),
    #(keys2 or {}), #counts > 0 and (', ' .. table.concat(counts, ', ')) or ''))
  return F
end

-- live fine shapes, live coarse shapes (every level), and the coarse ones by level ({ [k] = n })
local function fsCount(F)
  local a, b, byK = 0, 0, {}
  if not F then return 0, 0, byK end
  for _ in pairs(F.liveK[0]) do a = a + 1 end
  for _, k in ipairs(F.ks) do
    local n = 0
    for _ in pairs(F.liveK[k]) do n = n + 1 end
    byK[k], b = n, b + n
  end
  return a, b, byK
end

local function fsBlock(F, tx, ty) return math.floor(tx / F.B), math.floor(ty / F.B) end

-- Is the inner tile key still without its real things (and so wants its fine shape, F.fill)?
local function fsFillWanted(F, key)
  return F.fill and F.innerMade ~= nil and F.innerMade(key) == false
end

-- The split distances of the coarser levels (tiles from the car's to a block's square): a level k block (k >= 3) is
-- split into its four level k - 1 blocks within D[k]. The far ground's own quadtree (LOD_D, lodSetup) one level ahead:
-- a level k block is drawn only where the far ground draws level k - 1 or k, the two levels farbld.py stands its boxes
-- on (GROUND_LEVELS); level 3 also at least as far as the fine tiles reach (the blocks within <P>_BLOCKS0).
local function fsSplitD(F)
  local L = S.lod
  local G = L and L.D or nil
  local d2 = M.LOD_D2 or math.max(7, (S.cfg.farRadius or 16) - 2)
  local D = {}
  for k = 3, F.top do
    local g = G and G[k - 1] or math.floor(d2 * M.LOD_GROW ^ (k - 3) + 0.5)
    if k == 3 then g = math.max(g, F.B * fp(F, '_BLOCKS0')) end
    D[k] = math.max(g, D[k - 1] or 0)
  end
  return D
end

-- The shapes the car at tile (cx, cy) wants: want[k][key] = tiles from the car's tile to the shape's square
local function fsWant(F, cx, cy)
  local R, I = fp(F, '_RADIUS'), fp(F, '_INNER')
  local want = {}
  for _, k in ipairs(F.all) do want[k] = {} end
  if R <= I then return want end
  local fine = want[0]
  if not F.two then
    local W = math.min(R, fp(F, '_FINE_MAX'))
    for ty = cy - W, cy + W do
      for tx = cx - W, cx + W do
        local key = tx .. '_' .. ty
        if F.has[key] then
          local d = math.max(math.abs(tx - cx), math.abs(ty - cy))
          if d > I or fsFillWanted(F, key) then fine[key] = d end
        end
      end
    end
    return want
  end
  local D, B0 = fsSplitD(F), fp(F, '_BLOCKS0')
  F.splitD = D
  local bcx, bcy = fsBlock(F, cx, cy)
  local function visit(k, i, j)
    local s = fsSize(F, k)
    local x0, y0 = i * s, j * s
    local d = sqDist(cx, cy, x0, y0, x0 + s - 1, y0 + s - 1)
    if d > R then return end
    local key = i .. '_' .. j
    if k == 2 then
      if math.max(math.abs(i - bcx), math.abs(j - bcy)) <= B0 then
        for ty = y0, y0 + s - 1 do
          for tx = x0, x0 + s - 1 do
            local tk = tx .. '_' .. ty
            if F.has[tk] then
              local dt = math.max(math.abs(tx - cx), math.abs(ty - cy))
              if dt <= R and (dt > I or fsFillWanted(F, tk)) then fine[tk] = dt end
            end
          end
        end
      elseif F.has2[key] then
        want[2][key] = d
      end
    elseif d <= D[k] then
      for jj = 2 * j, 2 * j + 1 do
        for ii = 2 * i, 2 * i + 1 do visit(k - 1, ii, jj) end
      end
    elseif F.hasK[k][key] then
      want[k][key] = d
    end
  end
  local st = fsSize(F, F.top)
  for j = math.floor((cy - R) / st), math.floor((cy + R) / st) do
    for i = math.floor((cx - R) / st), math.floor((cx + R) / st) do visit(F.top, i, j) end
  end
  return want
end

-- Is shape (k, i, j) of the level the quadtree draws at its place (as if the radius reached it)? Only such a shape
-- stays in the band beyond the radius: a jump left level 3 blocks 66 tiles from the car in it, where the far ground
-- draws level 5 (tests/far_levels.lua). Call after fsWant (F.splitD).
local function fsLeaf(F, k, i, j, cx, cy)
  if not F.two then return true end
  local B0 = fp(F, '_BLOCKS0')
  local bcx, bcy = fsBlock(F, cx, cy)
  if k == 0 then
    local bx, by = fsBlock(F, i, j)
    return math.max(math.abs(bx - bcx), math.abs(by - bcy)) <= B0
  end
  local D = F.splitD or fsSplitD(F)
  if k == 2 then
    if math.max(math.abs(i - bcx), math.abs(j - bcy)) <= B0 then return false end
  else
    local s = fsSize(F, k)
    if sqDist(cx, cy, i * s, j * s, i * s + s - 1, j * s + s - 1) <= D[k] then return false end
  end
  if k >= F.top then return true end
  local a, b = fsAnc(F, k, i, j, k + 1)              -- (the levels from 2 to the top are all there: farSet)
  local s2 = fsSize(F, k + 1)
  return sqDist(cx, cy, a * s2, b * s2, a * s2 + s2 - 1, b * s2 + s2 - 1) <= D[k + 1]
end

-- What covers shape (k, i, j) once it is no longer wanted: 'up' and the level and key of a wanted coarser shape over
-- it, or 'down' (wanted finer shapes in it, or tiles inside the inner radius whose real things will draw them); nil
-- when nothing is wanted over its square
local function fsCover(F, want, k, i, j)
  for _, k2 in ipairs(F.ks) do
    if k2 > k then
      local a, b = fsAnc(F, k, i, j, k2)
      local key = a .. '_' .. b
      if want[k2][key] then return 'up', k2, key end
    end
  end
  if k == 0 then return nil end
  local c, I = F.cell, fp(F, '_INNER')
  local function any(kk, ii, jj)
    if kk == 0 then
      local key = ii .. '_' .. jj
      if want[0][key] then return true end
      return F.has[key] and c ~= nil and math.max(math.abs(ii - c[1]), math.abs(jj - c[2])) <= I
    end
    if kk < k and want[kk][ii .. '_' .. jj] then return true end
    if kk > 2 then
      for b = 2 * jj, 2 * jj + 1 do
        for a = 2 * ii, 2 * ii + 1 do if any(kk - 1, a, b) then return true end end
      end
    else
      local s = F.B
      for ty = jj * s, jj * s + s - 1 do
        for tx = ii * s, ii * s + s - 1 do if any(0, tx, ty) then return true end end
      end
    end
    return false
  end
  if any(k, i, j) then return 'down' end
  return nil
end

-- Is the cover of doomed shape (k, i, j) there? Returns covered, and whether a missing piece of it is still queued
local function fsCovered(F, k, i, j)
  local want, c, I = F.want or {}, F.cell, fp(F, '_INNER')
  for _, k2 in ipairs(F.ks) do
    if k2 > k then
      local a, b = fsAnc(F, k, i, j, k2)
      local key = a .. '_' .. b
      if want[k2] and want[k2][key] then
        if F.liveK[k2][key] then return true, false end
        return false, F.queued[k2][key] ~= nil
      end
    end
  end
  if k == 0 then return true, false end
  local ok, waiting = true, false
  local function inner(kk, ii, jj)
    local key = ii .. '_' .. jj
    if kk == 0 then
      if F.liveK[0][key] then return end
      if c and math.max(math.abs(ii - c[1]), math.abs(jj - c[2])) <= I then
        -- an inner tile: its real things draw it (its fine shape only fills in while they are missing)
        if F.has[key] and F.innerMade and F.innerMade(key) == false then
          ok = false
          if F.queued[0][key] then waiting = true end
        end
      elseif want[0][key] then
        ok = false
        if F.queued[0][key] then waiting = true end
      end
      return
    end
    if kk < k and want[kk][key] then
      if not F.liveK[kk][key] then
        ok = false
        if F.queued[kk][key] then waiting = true end
      end
      return
    end
    if kk > 2 then
      for b = 2 * jj, 2 * jj + 1 do
        for a = 2 * ii, 2 * ii + 1 do
          inner(kk - 1, a, b)
          if waiting then return end
        end
      end
    else
      local s = F.B
      for ty = jj * s, jj * s + s - 1 do
        for tx = ii * s, ii * s + s - 1 do
          inner(0, tx, ty)
          if waiting then return end
        end
      end
    end
  end
  inner(k, i, j)
  return ok, waiting
end

local function fsUpdate(F, cx, cy)
  if not S or not F or not F.any then return 0 end
  local R, I, n = fp(F, '_RADIUS'), fp(F, '_INNER'), 0
  F.cell = { cx, cy }
  local want = fsWant(F, cx, cy)
  F.want = want
  -- A shape no longer wanted stays until its cover is there (fsDrop). Its wait counts from when it was first doomed:
  -- reset at every update (a tile change every 11.6 s at 33 m/s, under the 20 s hold of the trees) it never ran out,
  -- and the coarse blocks the fine trees behind the car waited for came last in the queue: 428 fine far trees live,
  -- none removed, fps 91 -> 50 along the flight (PC l_A / l_A2 of 1860ef2). The coarser shapes such shapes wait for
  -- are made first (urgent).
  local urgent = {}
  for _, k in ipairs(F.all) do
    local s = fsSize(F, k)
    for key, f in pairs(F.liveK[k]) do
      local i, j = parse2(key)
      local d = sqDist(cx, cy, i * s, j * s, i * s + s - 1, j * s + s - 1)
      local was = f.doomed
      f.doomed, f.cover = nil, nil
      local drop = false
      if R <= I then
        drop = true
      elseif k == 0 and d <= I then
        f.inner = true                     -- dropped by fsDrop once the real things are there
      elseif want[k][key] then
        f.inner, f.innerAt = nil, nil
      else
        f.inner, f.innerAt = nil, nil
        local how, k2, key2 = fsCover(F, want, k, i, j)
        if how then
          f.doomed, f.cover = true, how
          if how == 'up' and not F.liveK[k2][key2] then urgent[k2 .. ':' .. key2] = true end
        elseif not (d > R and d <= R + s and fsLeaf(F, k, i, j, cx, cy)) then
          drop = true                      -- (the band beyond the radius stays: the car going back and forth)
        end
      end
      if drop then
        delete(f.id)
        F.liveK[k][key] = nil
        n = n + 1
      elseif f.doomed ~= was then
        f.doomedAt = nil
      end
    end
  end
  F.removed = (F.removed or 0) + n
  local q, nUrgent = {}, 0
  local tm = S.cfg.cell * S.cfg.square
  for _, k in ipairs(F.all) do
    local qk = {}
    F.queued[k] = qk
    for key, d in pairs(want[k]) do
      if not F.liveK[k][key] then
        local i, j = parse2(key)
        local u = urgent[k .. ':' .. key]
        q[#q + 1] = { key, u and -1 or d * tm, i, j, k }
        qk[key] = true
        if u then nUrgent = nUrgent + 1 end
      end
    end
  end
  table.sort(q, function(a, b)
    if a[2] ~= b[2] then return a[2] < b[2] end
    if a[5] ~= b[5] then return a[5] < b[5] end
    return a[1] < b[1]
  end)
  F.queue, F.pos = q, 1
  local live, live2, byK = fsCount(F)
  local lv = ''
  if F.levels then
    local parts = {}
    for _, k in ipairs(F.ks) do parts[#parts + 1] = string.format('l%d %d', k, byK[k] or 0) end
    local sd = {}
    for k = 3, F.top do sd[#sd + 1] = tostring(F.splitD and F.splitD[k] or '-') end
    lv = string.format(' [%s; split within %s tiles]', table.concat(parts, ', '), table.concat(sd, '/'))
  end
  log('I', 'ticino', string.format('%s at tile %d,%d: %d to make (%d first: covers of shapes behind), live %d fine + '
    .. '%d coarse%s, %d removed (radius %d tiles, fine within %d blocks, %s)', F.what, cx, cy, #q, nUrgent, live, live2,
    lv, n, R, fp(F, '_BLOCKS0'), F.two and 'coarse blocks in the base' or 'no coarse blocks in the base'))
  return n
end

-- Drop the shapes whose cover is there (looked at every 500 ms at most); returns the number dropped.
local function fsDrop(F, clock)
  if not S or not F or not F.any then return 0 end
  local now, n = clock(), 0
  if F.checkAt and now - F.checkAt < 500 then return 0 end
  F.checkAt = now
  local H = fp(F, '_HOLD_MS')
  -- a hold counts only from when nothing more is coming for it: an inner tile while its real things are still queued
  -- (F.coming: the houses, the objects queue has objects left to make; after a jump to Lugano the queues took minutes,
  -- and at 60 s the far houses of the town went: a band of bare paved ground with no house between the made houses and
  -- the far ones, PC photos from San Salvatore of 547c25a), a coarse shape that waits for the finer ones in it while
  -- they are still queued. A shape that waits for a coarser one waits from when it was doomed: the coarser one is made
  -- first (fsUpdate), and a wait reset while the set's queue was busy never ran out on a flight (PC l_A of 1860ef2)
  local coming = F.coming ~= nil and F.coming()
  local timedOut = 0
  for _, k in ipairs(F.all) do
    local live = F.liveK[k]
    for key, f in pairs(live) do
      local gone = false
      if f.inner then
        if not f.innerAt or coming then f.innerAt = now end
        gone = (F.innerMade and F.innerMade(key) == true)
        if not gone and now - f.innerAt > H then gone = true; timedOut = timedOut + 1 end
      elseif f.doomed then
        local i, j = parse2(key)
        local ok, waiting = fsCovered(F, k, i, j)
        if ok then
          gone = true
        else
          if not f.doomedAt or (f.cover == 'down' and waiting) then f.doomedAt = now end
          if now - f.doomedAt > H then gone = true; timedOut = timedOut + 1 end
        end
      end
      if gone then
        delete(f.id)
        live[key] = nil
        n = n + 1
      end
    end
  end
  F.dropped = (F.dropped or 0) + n
  F.timedOut = (F.timedOut or 0) + timedOut
  if F.onCheck then F.onCheck(now) end
  return n
end

local function fsFile(F, k)
  if k == 0 then return fp(F, '_FILE') end
  if k == 2 then return fp(F, '2_FILE') end
  return fp(F, 'L_FILE')
end

local function fsShape(F, k, tx, ty)
  if k <= 2 then return string.format(fsFile(F, k), S.level, tx, ty) end
  return string.format(fsFile(F, k), S.level, k, tx, ty)
end

-- Make queued shapes and drop the ones whose cover is there, for at most budgetMs; returns the number made.
local function fsStep(F, clock, budgetMs)
  if not S or not F or not F.any then return 0 end
  local t0, made = clock(), 0
  fsDrop(F, clock)
  local q, cfg = F.queue, S.cfg
  local tm = cfg.cell * cfg.square
  local I, c = fp(F, '_INNER'), F.cell
  while F.pos <= #q do
    local w = q[F.pos]
    F.pos = F.pos + 1
    local key, tx, ty, lvl = w[1], w[3], w[4], w[5]
    local live = F.liveK[lvl]
    if F.queued[lvl] then F.queued[lvl][key] = nil end
    local inner = lvl == 0 and c ~= nil and math.max(math.abs(tx - c[1]), math.abs(ty - c[2])) <= I
    -- an inner tile only while its real things are still missing (they may have come since it was queued)
    if live and not live[key] and (not inner or fsFillWanted(F, key)) then
      local ts = clock()
      local o = createObject('TSStatic')
      local shape = fsShape(F, lvl, tx, ty)
      if not F.first then
        F.first = true
        log('I', 'ticino', F.what .. ': first shape ' .. shape)
      end
      o:setField('shapeName', 0, shape)
      seen(shape)
      o:setField('collisionType', 0, 'None')
      o:setField('decalType', 0, 'None')
      o:setField('dynamic', 0, (wantDynamic() or M.FAR_DYNAMIC) and 'true' or 'false')
      o.canSave = false
      local size = fsSize(F, lvl) * tm
      o:setPosition(vec3(cfg.origin[1] + tx * size, cfg.origin[2] + ty * size, 0))
      o:registerObject('')
      S.group:addObject(o)
      if not M.FAR_DYNAMIC then fresh(o:getID()) end
      live[key] = { id = o:getID(), inner = inner or nil }
      made = made + 1
      S.stats[F.stat] = (S.stats[F.stat] or 0) + 1
      if F.onMade then F.onMade(key, lvl) end
      local dts = clock() - ts
      if dts > M.SLOW_SPAWN_MS then
        log('W', 'ticino', string.format('slow %s %.0f ms: %s', F.what, dts, (lvl > 0 and ('l' .. lvl .. '_') or '')
          .. key))
      end
    end
    if budgetMs and clock() - t0 > budgetMs then break end
  end
  return made
end

-- Are shapes of the set waiting for their cover (or, the houses, streamed houses for their far ones)?
local function fsHeld(F)
  if not F then return false end
  for _, k in ipairs(F.all) do
    for _, f in pairs(F.liveK[k]) do if f.inner or f.doomed then return true end end
  end
  return next(F.wait) ~= nil
end

local function fsPending(F) return F ~= nil and F.any and F.pos <= #F.queue or false end

function M.updateFarTrees(cx, cy) return S and fsUpdate(S.ft, cx, cy) or 0 end
function M.stepFarTrees(clock, budgetMs) return S and fsStep(S.ft, clock, budgetMs) or 0 end
function M.dropFarTrees(clock) return S and fsDrop(S.ft, clock) or 0 end
function M.farTreesHeld() return S ~= nil and fsHeld(S.ft) end
function M.farTreesPending() return S ~= nil and fsPending(S.ft) end

-- ------------------------------------------------------------------ far buildings: the streamed houses' side
-- Are the streamed houses of tile key all made, as the car's tile wants them now? nil: not known (tile not read yet)
function M.bldMade(key)
  if not S then return nil end
  local t = S.tiles[key]
  if t == nil then
    -- read again: the cache keeps the CACHE_TILES last read, so a tile read long ago goes first even while its houses
    -- stand round the car, and its far tile waited the whole hold over them (tests/far_levels.lua, a long drive)
    local tx, ty = parse2(key)
    tile(tx, ty)
    t = S.tiles[key]
  end
  if t == false then return true end
  if t == nil then return nil end
  local b = t.bld                       -- the indices of its houses (tile())
  if not b then return true end
  local tx, ty = parse2(key)
  local d = dist(tx, ty, S.cell)
  for _, i in ipairs(b) do
    if d <= (t[i].r or 0) then
      local k = key .. '#' .. i
      if not S.live[k] and not S.failedKey[k] then return false end
    end
  end
  return true
end

-- Are the far houses over tile (tx, ty) made (its fine tile, or a coarse block of any level over it)?
local function bldCovered(F, tx, ty)
  if F.live[tx .. '_' .. ty] then return true end
  for _, k in ipairs(F.ks) do
    local a, b = fsAnc(F, 0, tx, ty, k)
    if F.liveK[k][a .. '_' .. b] then return true end
  end
  return false
end

-- A streamed house's deletion (op of the objects queue) waits while far houses are coming for its tile: the town
-- does not open a hole at the buildings' radius while the far tile is still queued. Returns true when held.
bldHold = function(op)
  local F = S.fb
  if not F or not F.any or op.free or not F.want then return false end
  local tx, ty = op[3], op[4]
  local key = tx .. '_' .. ty
  if bldCovered(F, tx, ty) then return false end
  local c = F.cell
  if not c then return false end
  if math.max(math.abs(tx - c[1]), math.abs(ty - c[2])) <= fp(F, '_INNER') then return false end
  local coming = F.want[0][key] ~= nil
  if not coming then
    for _, k in ipairs(F.ks) do
      local a, b = fsAnc(F, 0, tx, ty, k)
      if F.want[k][a .. '_' .. b] then coming = true; break end
    end
  end
  if not coming then return false end
  local w = F.wait[key]
  if not w then
    w = { at = clock_() }
    F.wait[key] = w
  end
  w[#w + 1] = op
  return true
end

-- The held deletions of tile key back into the objects queue (its tail: stepDels takes them in the next burst)
local function bldRelease(F, key)
  local w = F.wait[key]
  if not w then return end
  F.wait[key] = nil
  local q = S.queue
  if not S.delFrom or S.delFrom > #q + 1 then S.delFrom = #q + 1 end
  for _, op in ipairs(w) do
    op.free = true
    q[#q + 1] = op
  end
end

function M.updateFarBld(cx, cy) return S and fsUpdate(S.fb, cx, cy) or 0 end
function M.stepFarBld(clock, budgetMs) return S and fsStep(S.fb, clock, budgetMs) or 0 end
function M.dropFarBld(clock) return S and fsDrop(S.fb, clock) or 0 end
function M.farBldHeld() return S ~= nil and fsHeld(S.fb) end
function M.farBldPending() return S ~= nil and fsPending(S.fb) end

-- the far sets of the base (stream.json farTrees, farTrees2, farBld, farBld2 and their block sizes)
farSets = function(cfg)
  S.ft = farSet('FAR_TREES', 'far trees', 'farTrees', cfg.farTrees, cfg.farTrees2, cfg.farTrees2Tiles)
  S.ft.innerMade = function(key) if M.forestMade then return M.forestMade(key) end return nil end
  S.fb = farSet('FAR_BLD', 'far houses', 'farBld', cfg.farBld, cfg.farBld2, cfg.farBld2Tiles, cfg.farBldL)
  S.fb.innerMade = M.bldMade
  S.fb.fill = true
  S.fb.coming = function() return M.addsQueued() > 0 end
  local F = S.fb
  F.onMade = function(key, lvl)
    if lvl == 0 then bldRelease(F, key); return end
    local bx, by = parse2(key)
    local n = fsSize(F, lvl)
    local x0, y0 = bx * n, by * n
    local rel = {}
    for wk in pairs(F.wait) do
      local tx, ty = parse2(wk)
      if tx >= x0 and tx < x0 + n and ty >= y0 and ty < y0 + n then rel[#rel + 1] = wk end
    end
    for _, wk in ipairs(rel) do bldRelease(F, wk) end
  end
  -- a far tile that never came (no file, a failed shape): the houses go after the hold
  F.onCheck = function(now)
    for key, w in pairs(F.wait) do
      if now - w.at > M.FAR_BLD_HOLD_MS then bldRelease(F, key) end
    end
  end
end

function M.hasFarLod() return S ~= nil and lodSetup() and true or false end
-- Has the base the coarser levels of the far houses (farbld.py levels 3..5, stream.json farBldL)?
function M.farBldLevels() return S ~= nil and S.fb ~= nil and S.fb.levels == true end

-- old far entries still waiting for their cover
function M.farDoomedLeft()
  if not (S and S.farDoomed) then return false end
  return next(S.farDoomed) ~= nil
end

function M.farPending()
  return S and (S.farPos <= #S.farQueue or M.farTreesPending() or M.farBldPending()) or false
end
function M.farGroundPending() return S ~= nil and S.farPos <= #S.farQueue end

-- ------------------------------------------------------------------ the work of a tile change in slices (SPLIT_MS)
-- S.split: old (the last tile whose queue was finished), new, far (updateFar was asked for), i (the stage), tiles, the
-- lists of retarget(), by (prio -> its operations). S.cell is the new tile from the start, as after a retarget().
local splitClock = nil              -- the clock of the slice at work (nil: all at once)
local splitEnd = 0
local function sliceOver() return splitClock ~= nil and splitClock() >= splitEnd end

-- The stages, in order; each returns true when it is done, false when it goes on in the next frame.
local SPLIT = {
  function(sp)                      -- 1: the objects of the tiles whose distance changes
    while sp.ti <= #sp.tiles do
      local w = sp.tiles[sp.ti]
      local t = tile(w[1], w[2], splitClock, splitClock and math.max(0.2, splitEnd - splitClock()) or nil)
      if not t and S.tiles[w[3]] == nil and S.parsing and S.parsing.key == w[3] then return false end   -- (half read)
      sp.ti = sp.ti + 1
      if t then tileOps(t, w[3], w[1], w[2], w[4], w[5], sp.lists[1], sp.lists[2], sp.lists[3]) end
      if sliceOver() then return false end
    end
    sp.lists[4], sp.from = S.queue, { 1, 1, 1, S.qpos }
    return true
  end,
  function(sp)                      -- 2: their order: a list for each prio, equals in the order retarget() has them
    local by, n = sp.by, 0
    for k = 1, 4 do
      local list = sp.lists[k]
      for i = sp.from[k], #list do
        local op = list[i]
        local p = prio(op, sp.new)
        local b = by[p]
        if not b then b = {}; by[p] = b end
        sp.n = sp.n + 1
        op[5], op[6] = p, sp.n
        b[#b + 1] = op
        n = n + 1
        if n % 128 == 0 and sliceOver() then sp.from[k] = i + 1; return false end
      end
      sp.from[k] = #list + 1
    end
    return true
  end,
  function(sp)                      -- 3: the far houses, once for retarget() and updateFar()
    if sp.far or (S.fb and S.fb.any) then M.updateFarBld(sp.new[1], sp.new[2]) end
    S.bldFor = not sp.far and S.fb and S.fb.any and sp.new or nil       -- (as retarget(): FAR_ONCE)
    return true
  end,
  function(sp)                      -- 4: the far ground
    if sp.far then updateFarGround(sp.far[1], sp.far[2]) end
    return true
  end,
  function(sp)                      -- 5: the far trees
    if sp.far then M.updateFarTrees(sp.far[1], sp.far[2]) end
    return true
  end,
  function(sp)                      -- 6: the queue
    local order, q = {}, {}
    for p in pairs(sp.by) do order[#order + 1] = p end
    table.sort(order)
    for _, p in ipairs(order) do
      for _, op in ipairs(sp.by[p]) do q[#q + 1] = op end
    end
    setQueue(q, sp.new)
    return true
  end,
}
local SPLIT_BLD = 3                 -- the stages from here on are one piece each (0.6 to 2 ms)

-- The stages for ms (nil: to the end). S.split is away while they run: an error in one drops the split, as an error in
-- retarget() ended that call, instead of coming again at every frame.
local function runSplit(clock, ms)
  local sp = S.split
  S.split = nil
  splitClock = clock
  splitEnd = clock and clock() + ms or 0
  local half = splitEnd - (ms or 0) / 2
  local first = true
  while SPLIT[sp.i] do
    if clock and not first and clock() >= (sp.i >= SPLIT_BLD and half or splitEnd) then break end
    first = false
    if not SPLIT[sp.i](sp) then break end
    sp.i = sp.i + 1
  end
  splitClock = nil
  if SPLIT[sp.i] then S.split = sp end
end

-- One slice; its time comes off what step() may take in the same frame (sliceMs)
slice = function(clock)
  local t0 = clock()
  runSplit(clock, math.max(0.5, M.SPLIT_MS))
  S.sliceMs = (S.sliceMs or 0) + clock() - t0
end

-- All that is left of a split, now
finishSplit = function() if S.split then runSplit(nil, nil) end end

-- retarget() in slices from here on? Not without a frame clock (settle), nor for a first place or a long way.
startSplit = function(cx, cy)
  local clock, sp = S.clock, S.split
  if M.SPLIT_MS <= 0 or not clock or not S.cell then return false end
  if sp and sp.new[1] == cx and sp.new[2] == cy then return true end
  -- a second tile change before the first one was finished: nothing was made meanwhile, so it starts again from the
  -- last finished tile, as if the car had come here straight
  local old, new = sp and sp.old or S.cell, { cx, cy }
  if dist(cx, cy, old) > M.SPLIT_TILES or dist(cx, cy, old) == 0 and not sp then return false end
  S.centre, S.cell = new, new
  sp = { old = old, new = new, far = sp and sp.far or nil, i = 1, ti = 1, tiles = {}, lists = { {}, {}, {} }, by = {},
         n = 0 }
  eachMoved(old, new, function(tx, ty, tk, d0, d1) sp.tiles[#sp.tiles + 1] = { tx, ty, tk, d0, d1 } end)
  S.split = sp
  slice(clock)
  S.stats.splits = (S.stats.splits or 0) + 1
  return true
end

-- updateFar() while a split is under way for the same tile: its stages do it; what the window hides changes at once
-- (the terrain moves in this frame). false: not for this tile.
splitFar = function(cx, cy, wcx, wcy, n)
  local sp, w = S.split, S.farWin
  if sp.new[1] ~= cx or sp.new[2] ~= cy then return false end
  S.farArgs = { cx, cy, wcx, wcy, n }
  local next_ = S.farNext
  if next_ and next_[1] == wcx and next_[2] == wcy then S.farNext = nil end
  S.farWin = { wcx, wcy, n }
  sp.far = S.farArgs
  if sp.i > SPLIT_BLD then sp.i = SPLIT_BLD end
  if not w or w[1] ~= wcx or w[2] ~= wcy or w[3] ~= n or next_ ~= S.farNext then M.refreshFarHide() end
  return true
end

-- The slice of this frame (settle)
function M.stepSplit(clock)
  S.clock, S.sliceMs = clock, 0
  if S.split then slice(clock) end
end
function M.splitPending() return S ~= nil and S.split ~= nil end

-- The Ticino server finished tiles that were skipped (files.lua): queue what the car's tile wants of them, the
-- collision cells and the far ground again. Objects already made are left as they are.
function M.refresh(cols)
  if not S or not S.cell then return 0 end
  finishSplit()
  local c = S.cell
  S.cell = nil
  local q = M.retarget(c[1], c[2])
  if cols ~= false and S.colXY then M.updateCols(S.colXY[1], S.colXY[2], true) end
  if S.farArgs then M.updateFar(unpack(S.farArgs)) end
  return q
end

function M.refreshFar()
  if S then S.bldFor = nil end      -- (FAR_ONCE: a jump leaves it set, and its houses were not worked out again)
  if S and S.farArgs then M.updateFar(unpack(S.farArgs)) end
end

-- Collision settings at run time (tests): the collision radius in tiles and the groups that never collide. Every
-- object of the tiles around is checked again through the queue.
function M.setCollision(radius, groupsOff)
  finishSplit()
  if radius then S.cfg.collisionRadius = radius end
  S.noCol = {}
  for _, g in ipairs(groupsOff or {}) do S.noCol[g] = true end
  for _, t in pairs(S.tiles) do if t then t.th = nil end end
  local c = S.cell
  if not c then return 0 end
  S.cell = nil
  S.colDirty = true            -- a collider switched off must go from the collision too
  return M.retarget(c[1], c[2])
end

function M.clear()
  if not S then return end
  S.split = nil
  for _, l in pairs(S.live) do delete(l.id) end
  for _, f in pairs(S.farLive) do delete(f.id) end
  for _, ids in pairs(S.col.live) do for _, id in ipairs(ids) do delete(id) end end
  if S.col.job then for _, id in ipairs(S.col.job.ids) do delete(id) end end
  S.col.live, S.col.cell, S.col.job, S.col.queue, S.col.liveTris, S.col.tris = {}, nil, nil, {}, {}, 0
  S.live, S.farLive, S.queue, S.qpos, S.delFrom, S.waitWarm = {}, {}, {}, 1, nil, nil
  S.dynLive, S.flipQ = {}, {}
  S.farQueue, S.farPos, S.farDoomed, S.farWant = {}, 1, nil, nil
  S.col.want, S.col.lastXY, S.col.trail, S.col.way, S.farSame, S.bldFor = nil, nil, nil, nil, nil, nil
  S.col.phys, S.col.hurry = nil, nil
  for _, F in ipairs({ S.ft, S.fb }) do
    for _, k in ipairs(F.all) do
      for _, f in pairs(F.liveK[k]) do delete(f.id) end
      F.liveK[k], F.queued[k] = {}, {}
    end
    F.live, F.live2, F.queue, F.pos, F.wait, F.want = F.liveK[0], F.liveK[2], {}, 1, {}, nil
  end
  S.failedKey = {}
end

-- A long jump: delete every streamed object at once (the far ground and the collision cells stay: updateFar and
-- updateCols handle them) and forget the queue, instead of deleting the old place's objects one queue entry at a time
-- after the new ones. Returns the number deleted.
function M.dropAll()
  if not S then return 0 end
  finishSplit()                      -- (its far ground, trees and houses stay)
  local n = 0
  for _, l in pairs(S.live) do delete(l.id); n = n + 1 end
  if n > 0 then S.colDirty = true end
  S.live, S.queue, S.qpos, S.colQEnd, S.cell, S.delFrom, S.waitWarm = {}, {}, 1, 0, nil, nil, nil
  S.fb.wait, S.failedKey = {}, {}       -- (the houses held for their far ones are gone too)
  S.dynLive, S.flipQ = {}, {}
  S.stats.deleted = S.stats.deleted + n
  return n
end

function M.maxRadius() return S and S.maxR or 0 end

-- DYN_FLIP check (tests): dynamic objects within SHADOW_RING of the car's tile that no flip is queued for (must be 0),
-- and those queued
function M.dynNear()
  if not S or not S.cell then return 0, 0 end
  local lost, queued = 0, 0
  for _, rec in pairs(S.dynLive) do
    if dist(rec[1], rec[2], S.cell) <= M.SHADOW_RING then
      if rec.q then queued = queued + 1 else lost = lost + 1 end
    end
  end
  return lost, queued
end

-- DYN_FLIP: objects waiting to be turned static?
function M.flipPending() return S ~= nil and S.flipQ ~= nil and #S.flipQ > 0 end

-- Turn the queued dynamic objects static (FLIP_MODE 'flip': setField; 'remake': a new static object of the same entry,
-- the dynamic one deleted), at most FLIP_MAX of them or budgetMs. Returns the number turned.
function M.flip(clock, budgetMs)
  if not M.flipPending() then return 0 end
  clock_ = clock
  local t0, n, q = clock(), 0, S.flipQ
  local i = 1
  while i <= #q do
    local key = q[i]
    i = i + 1
    local rec, l = S.dynLive[key], S.live[key]
    if rec and l and l.dyn then
      if M.FLIP_MODE == 'remake' then
        local tx, ty, idx = key:match('^(-?%d+)_(-?%d+)#(%d+)$')
        local t = tx and S.tiles[tx .. '_' .. ty]
        local e = t and t[tonumber(idx)]
        if e then
          -- the old one first: a named entry made twice would register its name twice
          delete(l.id)
          local ok, id = pcall(spawn, e, l.col, false)
          if ok and id then l.id = id
          else
            S.live[key] = nil
            S.failedKey[key] = true
            S.stats.failed = S.stats.failed + 1
          end
        else
          local o = scenetree.findObjectById(l.id)      -- the tile left the cache: flipped in place instead
          if o then o:setField('dynamic', 0, 'false') end
        end
      else
        local o = scenetree.findObjectById(l.id)
        if o then o:setField('dynamic', 0, 'false') end
      end
      l.dyn = nil
      S.dynLive[key] = nil
      n = n + 1
    elseif rec then
      rec.q = nil
    end
    if n >= M.FLIP_MAX or (budgetMs and clock() - t0 > budgetMs) then break end
  end
  -- what is left stays queued
  local rest = {}
  for j = i, #q do rest[#rest + 1] = q[j] end
  S.flipQ = rest
  S.stats.flipped = (S.stats.flipped or 0) + n
  if n > 0 then S.stats.flips = (S.stats.flips or 0) + 1 end
  return n
end

function M.stats()
  if not S then return nil end
  local live, col, dyn = 0, 0, 0
  for _, l in pairs(S.live) do
    live = live + 1
    if l.col then col = col + 1 end
    if l.dyn then dyn = dyn + 1 end
  end
  local far, farLod, farHidden, farLodHidden = 0, 0, 0, 0
  for _, f in pairs(S.farLive) do
    far = far + 1
    if (f.k or 0) > 0 then farLod = farLod + 1 end
    if f.hidden then farHidden = farHidden + 1 end
    if f.hidden and (f.k or 0) > 0 then farLodHidden = farLodHidden + 1 end
  end
  local doomed = 0
  for _ in pairs(S.farDoomed or {}) do doomed = doomed + 1 end
  local cells = 0
  for _ in pairs(S.col.live) do cells = cells + 1 end
  local farTrees, farTrees2 = fsCount(S.ft)
  local farBld, farBld2 = fsCount(S.fb)
  local held = 0
  for _, w in pairs(S.fb.wait) do held = held + #w end
  return { live = live, colliders = col, dynLive = dyn, flipped = S.stats.flipped or 0, far = far, farLod = farLod, farHidden = farHidden, farLodHidden = farLodHidden,
           farDoomed = doomed, farQueued = #S.farQueue - S.farPos + 1,
           farTrees = farTrees, farTrees2 = farTrees2, farBld = farBld, farBld2 = farBld2, bldHeld = held,
           farDropped = S.stats.farDropped or 0, colCells = cells, queued = #S.queue - S.qpos + 1, created = S.stats.created,
           deleted = S.stats.deleted, failed = S.stats.failed, tilesRead = S.stats.tilesRead,
           colFailed = S.col.failed or 0, colTris = S.col.tris or 0, colFfi = hasFfi and not S.col.noFfi }
end

-- One line of what lives and what waits (stream.lua logs it every COUNTS_EVERY_MS): what grows along a flight shows
-- next to the fps (the far trees of 1860ef2 grew 0 -> 428 unseen: the far set lines came only at tile changes)
function M.countsLine()
  if not S then return '' end
  local s = M.stats()
  local function fsLine(F)
    if not F or not F.any then return 'none' end
    local a, b, byK = fsCount(F)
    local inner, doomed = 0, 0
    for _, k in ipairs(F.all) do
      for _, f in pairs(F.liveK[k]) do
        if f.inner then inner = inner + 1 elseif f.doomed then doomed = doomed + 1 end
      end
    end
    local lv = ''
    if F.levels then
      local parts = {}
      for _, k in ipairs(F.ks) do parts[#parts + 1] = tostring(byK[k] or 0) end
      lv = ' [' .. table.concat(parts, '/') .. ']'
    end
    return string.format('%d fine + %d coarse%s (%d to make, %d over real ones, %d waiting for a cover; dropped %d, '
      .. 'timed out %d, removed %d)', a, b, lv, math.max(0, #F.queue - F.pos + 1), inner, doomed, F.dropped or 0,
      F.timedOut or 0, F.removed or 0)
  end
  return string.format('objects %d live (%d to make, %d to delete, %d houses held), far ground %d (%d coarse, %d hidden, '
    .. '%d to make, %d waiting), far trees %s, far houses %s, collision cells %d, shapes seen %d%s',
    s.live, M.addsQueued(), math.max(0, s.queued - M.addsQueued()), s.bldHeld, s.far, s.farLod, s.farHidden,
    math.max(0, s.farQueued), s.farDoomed, fsLine(S.ft), fsLine(S.fb), s.colCells, S.nSeen or 0,
    M.DYN_FLIP and string.format(', dynamic %d (%d to turn static; %d turned in %d flips)', s.dynLive,
      #(S.flipQ or {}), S.stats.flipped or 0, S.stats.flips or 0) or '')
end

local function warmWaiting() return S.waitWarm ~= nil and #S.waitWarm > 0 end
function M.pending() return S and (S.split ~= nil or S.qpos <= #S.queue or warmWaiting()) end
function M.queued() return S and (#S.queue - S.qpos + 1) or 0 end
-- objects still to make (the queue without its tail of deletions)
function M.addsQueued()
  if not S then return 0 end
  return math.max(0, math.min(S.delFrom or #S.queue + 1, #S.queue + 1) - S.qpos)
end
function M.delsPending() return S and not S.split and #S.queue >= math.max(S.delFrom or #S.queue + 1, S.qpos) end
-- Counters for the slow-frame log (cheap: no walk over the live objects). The slowest spawn since the last call.
function M.counts()
  if not S then return nil end
  local c = { created = S.stats.created, deleted = S.stats.deleted, colMade = S.stats.colMade or 0,
              maxSpawn = S.stats.maxSpawn or 0, maxShape = S.stats.maxShape, spawnMs = S.stats.spawnMs or 0,
              -- far shapes made and removed (the 50-100 ms frames of PC round 2 came with the far trees and houses)
              far = S.stats.farMade or 0, farDel = S.stats.farDropped or 0,
              ft = S.stats.farTrees or 0, ftDel = S.ft and S.ft.removed or 0,
              fb = S.stats.farBld or 0, fbDel = S.fb and S.fb.removed or 0,
              flipped = S.stats.flipped or 0, dynMade = S.stats.dynMade or 0,
              seen = S.nSeen or 0, lastSeen = S.lastSeen, tiles = S.stats.tilesRead, tilesSync = S.stats.tilesSync or 0,
              colDel = S.col.deleted or 0 }
  S.stats.maxSpawn, S.stats.maxShape, S.stats.spawnMs = 0, nil, 0
  return c
end
-- Are objects of the rings up to d (tiles from the car's) still queued? (the queue is sorted by ring: the head tells)
function M.nearPending(d)
  if S and S.split then return true end          -- (not known yet: everything behind the near objects waits)
  if not S or S.qpos > #S.queue then return false end
  return (S.queue[S.qpos][5] or 0) <= d
end
-- Are colliders (and deletions) of the last retarget still queued? (they come first in the queue)
function M.collidersPending() return S and (S.split ~= nil or S.qpos <= (S.colQEnd or 0)) end

return M
