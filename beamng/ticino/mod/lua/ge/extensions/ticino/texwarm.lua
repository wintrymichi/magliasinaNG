-- Ticino: the level's shared object textures cooked at the start, before any streamed object binds them.
-- PC 2026-11-01 (server mode, cold cache): house walls kept the "IMPORTING TEXTURE" placeholder for 10 minutes. The log
-- had t_bld_plaster_b / t_bld_ashlar_b cooked without error, but no "reloadResource File changed" for them (it came
-- for plaster_nm and ashlar_ao): a material bound while its colour map was still being cooked kept the placeholder.
-- So every material of the level's own art (not the per-sign/prop plates, not the terrain) gets one small quad in front
-- of the camera for FRAMES frames as the level starts (warmup.lua's way), before the streamer makes objects.
local M = {}

M.FRAMES = 120            -- frames the quads stay (the cook of ~100 materials took ~40 s once on the PC, cold)
M.SKIP = { '/art/shapes/props/', '/art/shapes/signs/', '/art/terrains/' }
M.MAX = 1200
-- The materials whose maps are DDS too. Since the base's textures became DDS (2026-12-23) the list, which looked for
-- .png, had left out 214 of 396 materials: their first draw (textures read, shaders made) came while driving.
-- false: only those with a PNG. Settings "texWarmDds".
M.DDS = true
-- Whole shapes drawn in the same frames (tests: is a first draw the shape's own cost, e.g. a castle's?): paths, put
-- SHAPE_DIST in front of the camera and left loaded under the ground like the large textures. Field "texwarm.SHAPES" of
-- ticino_stream_cfg.json.
M.SHAPES = {}
M.SHAPE_DIST = 250
-- One material of every kind of the level's art, on small shapes (warm_shapes.json, warmshape.py) KIND_DIST in front of the
-- camera in the same frames: the props, signs and shop signs are not among the quads (SKIP), so the shaders of their kinds
-- were made at their first draw, in a town (a guess for the 188 ms of Render on the square of Mendrisio, PC 2026-12-23).
-- Settings "kindWarm".
M.KINDS = true
M.KIND_DIST = 7
-- The shapes of the game itself that the zones place as objects, all eight (12 zone zips of draft ticino-pilota, 2026-12-23:
-- the other street furniture is Forest items). They are .DAE, slower to load than our .cdae: the umbrella took 96 and
-- 124 ms in one frame of a drive, the pump's base 39 ms on every lap, as a shape goes with its last object. Drawn
-- GAME_DIST in front of the camera in the same frames and kept under the ground till the level ends. {}: none.
M.GAME_SHAPES = {
  '/levels/italy/art/shapes/buildings/italy_clutter_bar_umbrella.DAE',
  '/levels/italy/art/shapes/buildings/italy_petrolstation_pump_a.DAE',
  '/levels/italy/art/shapes/buildings/italy_petrolstation_pump_b.DAE',
  '/levels/italy/art/shapes/buildings/italy_petrolstation_pump_c.DAE',
  '/levels/italy/art/shapes/buildings/italy_petrolstation_POS.DAE',
  '/levels/italy/art/shapes/buildings/italy_petrolstation_fireext.DAE',
  '/levels/italy/art/shapes/buildings/italy_petrolstation_concrete_base.DAE',
  '/art/shapes/objects/s_trashbag_pile_01.dae',
}
M.GAME_DIST = 25
-- The same kinds the other ways the game draws them, in PATH_FRAMES frames of their own after the quads. Audit of
-- 2026-12-23: the 82 kinds of the level's art are all in warm_shapes.json, in both vertex formats of the zones' shapes,
-- but as dynamic TSStatics without useInstanceRenderData; the streamer sets that field and turns its objects static;
-- the trees are Forest items (instanced, with wind) and the lakes WaterBlocks. That each needs shaders of its own
-- is a guess, so all three are off until flown. Fields of ticino_stream_cfg.json ("texwarm").
M.PATH_STATIC = false       -- the shapes of warm_shapes.json with useInstanceRenderData, dynamic and static
M.PATH_FOREST = false       -- one item of every forest type, near and far (its detail levels have other materials)
M.PATH_WATER = false        -- a small copy of the level's first lake (all have the same look)
M.PATH_FRAMES = 60
-- More textures kept loaded, by the first letters of their materials' names (the names end in a hash that changes with
-- the textures): region_base.py stops at 1000 MB, so most of 5.6 MB and less are out ('mp_steep_': 20 MB). {}: none.
M.KEEP_MORE = {}

local S, X

local function skip(p)
  for _, s in ipairs(M.SKIP) do if p:find(s, 1, true) then return true end end
  return false
end

-- the names of the level's materials with a map to read (PNG, or DDS with M.DDS); pick(name): its choice, SKIP or not
function M.list(level, pick)
  local out, files = {}, {}
  pcall(function() files = FS:findFiles('/levels/' .. level .. '/art/', '*.materials.json', -1, true, false) or {} end)
  for _, f in ipairs(files) do
    if pick or not skip(f) then
      local ok, d = pcall(jsonReadFile, f)
      if ok and type(d) == 'table' then
        for name, m in pairs(d) do
          if type(m) == 'table' and m.class == 'Material' and (not pick or pick(name)) then
            local png = false
            for _, st in ipairs(type(m.Stages) == 'table' and m.Stages or {}) do
              for _, v in pairs(st) do
                local ext = type(v) == 'string' and v:lower():sub(-4)
                if ext == '.png' or (M.DDS and ext == '.dds') then png = true end
              end
            end
            if png and #out < M.MAX then out[#out + 1] = name end
          end
        end
      end
    end
  end
  table.sort(out)
  return out
end

local function place()
  local p, fwd = core_camera.getPosition(), core_camera.getForward()
  fwd = vec3(fwd.x, fwd.y, fwd.z):normalized()
  local right = fwd:cross(vec3(0, 0, 1)):normalized()
  local up = right:cross(fwd):normalized()
  local cols = math.max(20, math.ceil(math.sqrt(2 * #S.ids)))      -- all in view, however many
  local step = math.min(0.25, 7.5 / cols)
  local rows = math.ceil(#S.ids / cols)
  for k, id in ipairs(S.ids) do
    local o = scenetree.findObjectById(id)
    if o then
      local c, r = (k - 1) % cols, math.floor((k - 1) / cols)
      o:setPosition(p + fwd * 6 + right * ((c - cols / 2) * step) + up * ((r - rows / 2) * step))
    end
  end
end

-- one small double-sided quad of material name (its id, or nil)
local function quad(objName, name, s)
  local ok, id = pcall(function()
    local o = createObject('ProceduralMesh')
    o:registerObject(objName)
    o.canSave = false
    local v = { { x = -s, y = 0, z = -s }, { x = s, y = 0, z = -s }, { x = s, y = 0, z = s }, { x = -s, y = 0, z = s } }
    local fv = {}
    for i = 1, 4 do fv[i] = { v = i - 1, n = 0, u = i - 1 } end
    o:createMesh({ { { verts = v, normals = { { x = 0, y = -1, z = 0 } },
      uvs = { { u = 0, v = 1 }, { u = 1, v = 1 }, { u = 1, v = 0 }, { u = 0, v = 0 } },
      faces = { fv[1], fv[2], fv[3], fv[1], fv[3], fv[4], fv[1], fv[3], fv[2], fv[1], fv[4], fv[3] },
      material = name } } })
    return o:getID()
  end)
  return ok and id or nil
end

-- The large textures of the level (keep_mats.json, region_base.py: the 2048-4096 px atlases of the houses made by hand)
-- stay loaded: a quad of a material of each lives under the ground until the level ends. Without it the texture went
-- with the last house that used it and was read again with the next one, 50-75 ms in one frame (PC 2026-12-23, T5/T6).
M.KEEP = true
M.KEEP_DEPTH = 3000         -- m under the camera of the start

local K

-- SHAPES as real objects (drawn as the streamer's: a material's shader for a quad need not be the one for a shape)
local function shapesStart(list)
  local ids = {}
  for _, path in ipairs(list) do
    local ok, id = pcall(function()
      local o = createObject('TSStatic')
      o:setField('shapeName', 0, path)
      o:setField('collisionType', 0, 'None')
      o:setField('decalType', 0, 'None')
      o:setField('dynamic', 0, 'true')
      o.canSave = false
      o:registerObject('')
      return o:getID()
    end)
    if ok and id then ids[#ids + 1] = id end
  end
  if #list > 0 then log('I', 'ticino', string.format('shapes warmed: %d of %d', #ids, #list)) end
  return ids
end

function M.keepStart(level)
  M.keepClear()
  local shapes, kinds, game = shapesStart(M.SHAPES), {}, shapesStart(M.GAME_SHAPES)
  if M.KINDS then
    local okr, txt = pcall(readFile, '/levels/' .. level .. '/warm_shapes.json')
    local okj, paths = false, nil
    if okr and txt then okj, paths = pcall(jsonDecode, txt) end
    if okj and type(paths) == 'table' then kinds = shapesStart(paths) end
  end
  if #shapes + #kinds + #game > 0 then K = { ids = {}, shapes = shapes, kinds = kinds, game = game, frames = 0 } end
  if not M.KEEP then return end
  local ok, s = pcall(readFile, '/levels/' .. level .. '/keep_mats.json')
  local ok2, list = false, nil
  if ok and s then ok2, list = pcall(jsonDecode, s) end
  if #M.KEEP_MORE > 0 then
    local has = {}
    if not (ok2 and type(list) == 'table') then ok2, list = true, {} end
    for _, name in ipairs(list) do has[name] = true end
    for _, name in ipairs(M.list(level, function(n)
      for _, q in ipairs(M.KEEP_MORE) do if n:sub(1, #q) == q then return not has[n] end end
    end)) do list[#list + 1] = name end
  end
  if not (ok2 and type(list) == 'table' and #list > 0) then return end
  K = { ids = {}, shapes = shapes, kinds = kinds, game = game, frames = 0 }
  for k, name in ipairs(list) do
    local id = quad('ticino_texkeep_' .. k, name, 0.1)
    if id then K.ids[#K.ids + 1] = id end
  end
  log('I', 'ticino', string.format('large textures kept loaded: %d of %d materials', #K.ids, #list))
end

-- the quads in front of the camera while the warm-up runs (a texture may be read at the first draw), then out of sight
local function keepPlace()
  if not K or K.parked then return end
  K.frames = K.frames + 1
  local park = K.frames >= M.FRAMES
  local p, fwd = core_camera.getPosition(), core_camera.getForward()
  local at = p + vec3(fwd.x, fwd.y, fwd.z):normalized() * 6
  if park then at = p - vec3(0, 0, M.KEEP_DEPTH) end
  for _, id in ipairs(K.ids) do
    local o = scenetree.findObjectById(id)
    if o then o:setPosition(at) end
  end
  local far = park and at or p + vec3(fwd.x, fwd.y, fwd.z):normalized() * M.SHAPE_DIST
  for _, id in ipairs(K.shapes) do
    local o = scenetree.findObjectById(id)
    if o then o:setPosition(far) end
  end
  for k, id in ipairs(K.kinds) do           -- one above the other
    local o = scenetree.findObjectById(id)
    if o then
      o:setPosition(park and at or p + vec3(fwd.x, fwd.y, fwd.z):normalized() * M.KIND_DIST + vec3(0, 0, (k - 1.5) * 2.5))
    end
  end
  for k, id in ipairs(K.game) do            -- one above the other too
    local o = scenetree.findObjectById(id)
    if o then
      o:setPosition(park and at or p + vec3(fwd.x, fwd.y, fwd.z):normalized() * M.GAME_DIST
        + vec3(0, 0, (k - (#K.game + 1) / 2) * 3))
    end
  end
  K.parked = park
end

-- only the large textures let go (stream.lua watchMemory): the shapes and kinds under the ground stay
function M.keepTexturesClear()
  if not K then return end
  for _, id in ipairs(K.ids) do
    local o = scenetree.findObjectById(id)
    if o then o:delete() end
  end
  K.ids = {}
end

function M.keepClear()
  if not K then return end
  for _, id in ipairs(K.ids) do
    local o = scenetree.findObjectById(id)
    if o then o:delete() end
  end
  for _, l in ipairs({ K.shapes, K.kinds, K.game }) do
    for _, id in ipairs(l) do
      local o = scenetree.findObjectById(id)
      if o then o:delete() end
    end
  end
  K = nil
end

function M.keepStats() return K and { n = #K.ids, parked = K.parked or false } end

-- ---- the other ways of drawing (PATH_STATIC, PATH_FOREST, PATH_WATER): made after the quads, gone after PATH_FRAMES
local WATER = { 'baseColor', 'clarity', 'cubemap', 'depthGradientMax', 'depthGradientTex', 'foamTex', 'rippleTex',
                'fresnelBias', 'fresnelPower', 'fullReflect', 'overallRippleMagnitude', 'overallWaveMagnitude',
                'reflectivity', 'specularPower', 'waterFogDensity', 'wetDarkening', 'wetDepth' }
local WATER3 = { 'rippleDir', 'rippleMagnitude', 'rippleSpeed', 'rippleTexScale',
                 'waveDir', 'waveMagnitude', 'waveSpeed' }
local FOREST = { 'shapeFile', 'radius', 'mass', 'rigidity', 'tightnessCoefficient', 'dampingCoefficient', 'windScale',
                 'trunkBendScale', 'branchAmp', 'detailAmp', 'detailFreq', 'annotation' }

local function copyFields(from, to, fields, last)
  for _, f in ipairs(fields) do
    for i = 0, last do
      local v = from:getField(f, i)
      if v and v ~= '' then to:setField(f, i, v) end
    end
  end
end

local function pathStatic(level, at)
  local paths = jsonDecode(readFile('/levels/' .. level .. '/warm_shapes.json'))
  for k, path in ipairs(paths) do
    for d = 0, 1 do                         -- side by side, the static ones above
      local o = createObject('TSStatic')
      o:setField('shapeName', 0, path)
      o:setField('collisionType', 0, 'None')
      o:setField('decalType', 0, 'None')
      o:setField('useInstanceRenderData', 0, 'true')
      o:setField('dynamic', 0, d == 0 and 'true' or 'false')
      o.canSave = false
      o:setPosition(at(M.KIND_DIST, (k - (#paths + 1) / 2) * 2.6, (d - 0.5) * 2.6))
      o:registerObject('')
      X.ids[#X.ids + 1] = o:getID()
      X.n = X.n + 1
    end
  end
end

-- Twins of the types that collide with nothing, and the Forest emptied, not deleted, as in forest.lua: deleting one
-- whose items were in the static collision hung the game.
local function pathForest(at)
  local names = {}
  for _, n in ipairs(scenetree.findClassObjects('TSForestItemData') or {}) do
    if not n:find('_tc[nw]') then names[#names + 1] = n end
  end
  table.sort(names)
  local f = scenetree.findObject('ticino_forest_warm')
  if not f then
    f = createObject('Forest')
    f.canSave = false
    f:registerObject('ticino_forest_warm')
    if scenetree.MissionGroup then scenetree.MissionGroup:addObject(f) end
  end
  X.forest, X.items = f:getID(), {}
  local fd = f:getData()
  for k, n in ipairs(names) do
    pcall(function()                        -- one type that fails does not stop the others
      local d = scenetree.findObject(n .. '_tcw')
      if not d then
        local api = worldEditorCppApi
        d = api and api.createObject and api.createObject('TSForestItemData') or createObject('TSForestItemData')
        copyFields(scenetree.findObject(n), d, FOREST, 0)
        d:setField('collidable', 0, '0')
        d:registerObject(n .. '_tcw')
        if Sim and Sim.getDataBlockSet then Sim.getDataBlockSet():addObject(d) end
      end
      local c, r = (k - 1) % 12, math.floor((k - 1) / 12)
      for _, dist in ipairs({ 40, 400 }) do
        local m = MatrixF(true)
        m:setFromEuler(vec3(0, 0, 0))
        m:setPosition(at(dist + r * 6, (c - 5.5) * dist / 12, -2))
        local it = fd:createNewItem(d, m, 1)
        if it then X.items[#X.items + 1] = it; X.n = X.n + 1 end
      end
    end)
  end
end

local function pathWater(at)
  local src
  for _, n in ipairs(scenetree.findClassObjects('WaterBlock') or {}) do src = src or scenetree.findObject(n) end
  if not src then return end
  local o = createObject('WaterBlock')
  copyFields(src, o, WATER, 0)
  copyFields(src, o, WATER3, 2)
  o:setField('gridElementSize', 0, '5')
  o.canSave = false
  o:setPosition(at(30, 0, -4))              -- the camera stays outside it
  o:setScale(vec3(20, 20, 1))
  o:registerObject('')
  X.ids[#X.ids + 1] = o:getID()
  X.n = X.n + 1
end

local function pathsStart(level)
  if not (M.PATH_STATIC or M.PATH_FOREST or M.PATH_WATER) then return end
  X = { ids = {}, n = 0, frames = 0 }
  local p, fwd = core_camera.getPosition(), core_camera.getForward()
  fwd = vec3(fwd.x, fwd.y, 0):normalized()
  local right = fwd:cross(vec3(0, 0, 1)):normalized()
  local function at(d, r, u) return p + fwd * d + right * r + vec3(0, 0, u) end
  for _, w in ipairs({ { 'PATH_STATIC', function() pathStatic(level, at) end },
                       { 'PATH_FOREST', function() pathForest(at) end },
                       { 'PATH_WATER', function() pathWater(at) end } }) do
    if M[w[1]] then
      local n = X.n
      local ok, err = pcall(w[2])
      log(ok and 'I' or 'W', 'ticino', string.format('warm-up %s: %d objects%s', w[1], X.n - n,
        ok and '' or ', stopped: ' .. tostring(err)))
    end
  end
end

local function pathsClear()
  if not X then return end
  for _, id in ipairs(X.ids) do
    local o = scenetree.findObjectById(id)
    if o then o:delete() end
  end
  local f = X.forest and scenetree.findObjectById(X.forest)
  if f then
    local fd = f:getData()
    for _, it in ipairs(X.items) do pcall(function() fd:removeItem(it) end) end
  end
  X = nil
end

function M.start(level)
  M.clear()
  M.keepStart(level)
  local mats = M.list(level)
  S = { ids = {}, frames = 0, failed = 0, n = #mats, level = level }
  for k, name in ipairs(mats) do
    local id = quad('ticino_texwarm_' .. k, name, 0.1)
    if id then S.ids[#S.ids + 1] = id else S.failed = S.failed + 1 end
  end
  log('I', 'ticino', string.format('texture warm-up: %d materials of the level art, %d quads (%d failed)', #mats,
    #S.ids, S.failed))
  if #S.ids == 0 and not K then S = nil end
end

-- each frame while it runs (true: still running)
function M.step()
  if X then
    X.frames = X.frames + 1
    if X.frames < M.PATH_FRAMES then return true end
    pathsClear()
    return false
  end
  if not S then return false end
  pcall(place)
  pcall(keepPlace)
  S.frames = S.frames + 1
  if S.frames < M.FRAMES then return true end
  log('I', 'ticino', string.format('texture warm-up done: %d quads for %d frames', #S.ids, S.frames))
  local level = S.level
  M.clear()
  local ok, err = pcall(pathsStart, level)
  if not ok then log('W', 'ticino', 'warm-up of the other ways of drawing: ' .. tostring(err)); pathsClear() end
  return X ~= nil
end

function M.clear()
  pathsClear()
  if not S then return end
  for _, id in ipairs(S.ids) do
    local o = scenetree.findObjectById(id)
    if o then o:delete() end
  end
  S = nil
end

function M.running() return S ~= nil or X ~= nil end

-- ---- Rolling warm-up of the sign plates while driving (PC flight j_A 2026-11-01, 76c3d7e, warm cache: the first spawn
-- of direction_signs.cdae took 195 ms and of props_signs 230 ms in zone ti_0_1, one frame each: a shape lists 45-77
-- sign materials, each with a PNG of its own, all loaded in the frame the shape comes). A shape whose path matches
-- ROLL_PATTERNS is held in the objects queue (objects.warmReady) until the sign materials it names (warmup_mats.json,
-- read from the material list at the end of the .cdae) have each been drawn on a tiny quad at the camera, ROLL_PER_FRAME
-- new materials a frame, for ROLL_FRAMES frames; never longer than ROLL_WAIT_MS. Settings "signWarm".
M.ROLL = true
M.ROLL_PATTERNS = { '/signs/', 'props_sign', 'fuel', '/shopfronts/shop_', '/catene/cat_' }
M.ROLL_PER_FRAME = 3
M.ROLL_FRAMES = 3
M.ROLL_WAIT_MS = 6000
M.ROLL_TAIL = 131072        -- bytes at the end of a .cdae read for its material names
M.ROLL_SIZE = 0.002         -- half size of a quad (m), ROLL_DIST in front of the camera: a pixel or two
M.ROLL_DIST = 0.5
-- The large sign textures (roll_mats.json, region_base.py: { material = bytes }, the shop signs' pages of 2048 px and the
-- chains' of up to 1024 x 8192: 17 pages in one shop front of Mendrisio, 569 ms in the frame that made it, PC
-- 2026-12-23) come the same way, one new material every ROLL_BIG_EVERY frames, and their quads are kept under the
-- ground up to HOLD_MB of textures, the longest unused going first: a quad deleted takes its texture with it before the
-- shape is there. A shape seen again after that is held again. Settings "signHoldMb" (0: not, as before).
M.HOLD_MB = 400             -- by material: a sign and its board name the same page, so about half of it in memory
M.ROLL_BIG_EVERY = 3
M.ROLL_BIG_WAIT_MS = 15000

local R

function M.rollInit(level)
  R = { set = {}, warm = {}, shapes = {}, queue = {}, qpos = 1, live = {}, n = 0,
        bytes = {}, held = {}, heldBytes = 0, use = 0, frame = 0, bigIn = 0,
        stats = { shapes = 0, mats = 0, made = 0, failed = 0, timeouts = 0, scanMs = 0 } }
  local ok, s = pcall(readFile, '/levels/' .. level .. '/warmup_mats.json')
  local ok2, list = false, nil
  if ok and s then ok2, list = pcall(jsonDecode, s) end
  local n = 0
  for _, m in ipairs(ok2 and type(list) == 'table' and list or {}) do R.set[m] = true; n = n + 1 end
  local big = 0
  if (M.HOLD_MB or 0) > 0 then
    local okr, txt = pcall(readFile, '/levels/' .. level .. '/roll_mats.json')
    local okj, sizes = false, nil
    if okr and txt then okj, sizes = pcall(jsonDecode, txt) end
    for m, b in pairs(okj and type(sizes) == 'table' and sizes or {}) do
      if type(b) == 'number' then R.set[m] = true; R.bytes[m] = b; n = n + 1; big = big + 1 end
    end
  end
  if n == 0 then R = nil end
  log('I', 'ticino', string.format('sign warm-up while driving: %s (%d sign materials, %d large)', R and 'on' or 'off',
    n, big))
end

local function rollMatch(shape)
  for _, p in ipairs(M.ROLL_PATTERNS) do if shape:find(p, 1, true) then return true end end
  return false
end

local function scan(shape, clock)
  local t0 = clock()
  local mats = {}
  local ok, data = pcall(readFile, shape)
  if ok and type(data) == 'string' then
    local seen = {}
    for w in data:sub(-M.ROLL_TAIL):gmatch('[%w_]+') do
      if R.set[w] and not seen[w] then seen[w] = true; mats[#mats + 1] = w end
    end
  end
  R.stats.scanMs = R.stats.scanMs + clock() - t0
  return mats
end

-- may objects.lua spawn this shape now? (true: no sign plates to warm, warmed, or waited ROLL_WAIT_MS)
function M.shapeReady(shape, clock)
  if not R or type(shape) ~= 'string' then return true end
  local s = R.shapes[shape]
  if s == nil then
    if not rollMatch(shape) then R.shapes[shape] = false return true end
    local mats = scan(shape, clock)
    local todo = 0
    for _, m in ipairs(mats) do
      if not R.warm[m] then
        todo = todo + 1
        if R.warm[m] == nil then R.warm[m] = false; R.queue[#R.queue + 1] = m end
      end
    end
    s = { mats = mats, t0 = clock(), done = todo == 0 }
    for _, m in ipairs(mats) do if R.bytes[m] then s.big = true end end
    R.shapes[shape] = s
    R.stats.shapes = R.stats.shapes + 1
  end
  if s and s.big then                       -- its textures in use now; one let go since then is asked for again
    R.use = R.use + 1
    for _, m in ipairs(s.mats) do
      local h = R.held[m]
      if h then
        h.use = R.use
        if not s.done then h.wait = R.frame end
      elseif R.bytes[m] and R.warm[m] == nil then
        if s.done then s.done, s.t0 = false, clock() end
        R.warm[m] = false
        R.queue[#R.queue + 1] = m
      end
    end
  end
  if not s or s.done then return true end
  for _, m in ipairs(s.mats) do
    if not R.warm[m] then
      if clock() - s.t0 > (s.big and M.ROLL_BIG_WAIT_MS or M.ROLL_WAIT_MS) then
        s.done = true
        R.stats.timeouts = R.stats.timeouts + 1
        log('W', 'ticino', 'sign warm-up: waited too long for ' .. shape)
        return true
      end
      return false
    end
  end
  s.done = true
  return true
end

-- the quad of a large texture goes under the ground; past HOLD_MB the longest unused go (never one asked for since)
local function hold(l)
  R.use = R.use + 1
  R.held[l.mat] = { id = l.id, use = R.use }
  R.heldBytes = R.heldBytes + R.bytes[l.mat]
  local o = scenetree.findObjectById(l.id)
  if o then pcall(function() o:setPosition(core_camera.getPosition() - vec3(0, 0, M.KEEP_DEPTH)) end) end
  while R.heldBytes > M.HOLD_MB * 1e6 do
    local old
    for m, h in pairs(R.held) do             -- (one a held shape waits for stays, HOLD_MB or not)
      if m ~= l.mat and R.frame - (h.wait or -99) > 60 and (not old or h.use < R.held[old].use) then old = m end
    end
    if not old then break end
    local q = scenetree.findObjectById(R.held[old].id)
    if q then q:delete() end
    R.heldBytes = R.heldBytes - R.bytes[old]
    R.held[old], R.warm[old] = nil, nil
    R.stats.let = (R.stats.let or 0) + 1
  end
end

-- each frame: new quads for the queued materials, the old ones aged and deleted. Returns the quads made now.
function M.roll()
  if not R then return 0 end
  local made, quads = 0, 0
  for i = #R.live, 1, -1 do
    local l = R.live[i]
    l.frames = l.frames + 1
    if l.frames >= M.ROLL_FRAMES then
      R.warm[l.mat] = true
      if R.bytes[l.mat] then
        hold(l)
      else
        local o = scenetree.findObjectById(l.id)
        if o then o:delete() end
      end
      table.remove(R.live, i)
    end
  end
  R.bigIn, R.frame = R.bigIn - 1, R.frame + 1
  while made < M.ROLL_PER_FRAME and R.qpos <= #R.queue do
    local m = R.queue[R.qpos]
    if R.bytes[m] and not R.warm[m] then
      if R.bigIn > 0 or made > 0 then break end          -- one large texture, alone in its frame
      R.bigIn = M.ROLL_BIG_EVERY
      made = M.ROLL_PER_FRAME - 1
    end
    R.qpos = R.qpos + 1
    if not R.warm[m] then
      R.n = R.n + 1
      local id = quad('ticino_signwarm_' .. R.n, m, M.ROLL_SIZE)
      if id then
        R.live[#R.live + 1] = { id = id, mat = m, frames = 0 }
        R.stats.made = R.stats.made + 1
        quads = quads + 1
        made = made + 1
      else
        R.warm[m] = true                    -- no quad (no ProceduralMesh?): never hold a shape for it
        R.stats.failed = R.stats.failed + 1
      end
      R.stats.mats = R.stats.mats + 1
    end
  end
  if made > 0 then R.busy = true end
  if R.qpos > #R.queue and #R.queue > 0 then R.queue, R.qpos = {}, 1 end
  if R.busy and #R.live == 0 and #R.queue == 0 then
    R.busy = false
    local t = R.stats
    log('I', 'ticino', string.format('sign warm-up: %d materials of %d shapes warmed so far (%d failed, %d waits too long, '
      .. 'scans %.0f ms)', t.made, t.shapes, t.failed, t.timeouts, t.scanMs))
  end
  if #R.live > 0 then
    pcall(function()
      local p, fwd = core_camera.getPosition(), core_camera.getForward()
      local at = p + vec3(fwd.x, fwd.y, fwd.z):normalized() * M.ROLL_DIST
      for _, l in ipairs(R.live) do
        local o = scenetree.findObjectById(l.id)
        if o then o:setPosition(at) end
      end
    end)
  end
  return quads
end

function M.rollStats() return R and R.stats end

function M.rollClear()
  if not R then return end
  for _, h in pairs(R.held) do
    local o = scenetree.findObjectById(h.id)
    if o then o:delete() end
  end
  for _, l in ipairs(R.live) do
    local o = scenetree.findObjectById(l.id)
    if o then o:delete() end
  end
  R = nil
end

return M
