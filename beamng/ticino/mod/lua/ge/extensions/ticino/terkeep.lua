-- Ticino streaming: the terrain's cooked textures kept loaded between two moves of the window (stream.lua
-- TER_KEEP). At every terrainFile the game lets go of the texture arrays of all terrain materials and reads their ~41
-- files of terrainMaterialCache again in the frame that draws the block, ~35 ms. A texture that something else still uses
-- comes from memory: in the logs of 2026-12-23 the materials that share files with one already done take 0.3 ms, the
-- others 1-19 ms. So each file gets a small quad whose material names it, drawn a moment at the camera and then parked
-- far under the ground. The game does share the texture between a Material and the terrain: a move 81 -> 66 ms, shadows in
-- its frame 39 -> 24, no more video memory (PC flight 2026-12-23). The file is
-- given to three maps of the material because a texture is shared only among uses of the same kind (sRGB, normal, linear).
local tercache = require('ticino/tercache')

local M = {}

M.WAIT_FRAMES = 300         -- frames (the calm ones: stream.lua's gate) after the first terrain before the cache is looked at (a cold cache is being filled)
M.TRIES = 20                -- looks, one every TRY_FRAMES, before going on with the files there are
M.TRY_FRAMES = 60
M.PER_FRAME = 2             -- quads made a frame
M.SHOW_FRAMES = 5           -- frames a quad stays at the camera, ~2 pixels
M.SIZE, M.DIST, M.DEPTH = 0.0006, 0.5, 3000
M.MAPS = { 'baseColorMap', 'normalMap', 'roughnessMap' }

local S

function M.start(files) M.clear(); S = { files = files, frame = 0, tries = 0, live = {}, ids = {}, mats = {}, failed = 0, i = 1 } end

local function make(k, file)
  local name = 'ticino_terkeep_' .. k
  return pcall(function()
    local m = createObject('Material')
    m:setField('mapTo', 0, name)
    m:setField('version', 0, '1.5')
    m:setField('activeLayers', 0, '1')
    for _, f in ipairs(M.MAPS) do m:setField(f, 0, file) end
    m.canSave = false
    m:registerObject(name)
    S.mats[#S.mats + 1] = m:getID()
    local o = createObject('ProceduralMesh')
    o:registerObject(name .. '_q')
    o.canSave = false
    local s = M.SIZE
    local fv = {}
    for i = 1, 4 do fv[i] = { v = i - 1, n = 0, u = i - 1 } end
    o:createMesh({ { { verts = { { x = -s, y = 0, z = -s }, { x = s, y = 0, z = -s }, { x = s, y = 0, z = s }, { x = -s, y = 0, z = s } },
      normals = { { x = 0, y = -1, z = 0 } }, uvs = { { u = 0, v = 1 }, { u = 1, v = 1 }, { u = 1, v = 0 }, { u = 0, v = 0 } },
      faces = { fv[1], fv[2], fv[3], fv[1], fv[3], fv[4], fv[1], fv[3], fv[2], fv[1], fv[4], fv[3] }, material = name } } })
    S.ids[#S.ids + 1] = o:getID()
    S.live[#S.live + 1] = { id = o:getID(), frames = 0 }
  end)
end

-- each frame. Returns true in a frame that made quads.
function M.step()
  if not S or S.done then return false end
  S.frame = S.frame + 1
  if S.frame < M.WAIT_FRAMES then return false end
  if not S.list then
    if (S.frame - M.WAIT_FRAMES) % M.TRY_FRAMES ~= 0 then return false end
    local list = {}
    for _, f in ipairs(S.files) do if FS:fileExists(f) then list[#list + 1] = f end end
    S.tries = S.tries + 1
    if #list < #S.files and S.tries < M.TRIES then return false end
    S.list = list
  end
  local p, fwd = core_camera.getPosition(), core_camera.getForward()
  local at = p + vec3(fwd.x, fwd.y, fwd.z):normalized() * M.DIST
  for i = #S.live, 1, -1 do
    local l = S.live[i]
    l.frames = l.frames + 1
    local o = scenetree.findObjectById(l.id)
    local park = l.frames > M.SHOW_FRAMES
    if o then o:setPosition(park and p - vec3(0, 0, M.DEPTH) or at) end
    if park then table.remove(S.live, i) end
  end
  local made = 0
  while made < M.PER_FRAME and S.i <= #S.list do
    local ok, err = make(S.i, S.list[S.i])
    if not ok then
      S.failed = S.failed + 1
      if S.failed == 1 then log('W', 'ticino', 'terrain texture not kept: ' .. tostring(err)) end
    end
    S.i, made = S.i + 1, made + 1
  end
  if made == 0 and #S.live == 0 then
    S.done = true
    log('I', 'ticino', string.format('terrain textures kept loaded: %d of %d files (%d not in the cache, %d failed)', #S.ids,
      #S.files, #S.files - #S.list, S.failed))
  end
  return made > 0
end

function M.done() return not S or S.done or false end
function M.stats() return S and { n = #S.ids, done = S.done or false, failed = S.failed } end

function M.clear()
  if not S then return end
  for _, l in ipairs({ S.ids, S.mats }) do
    for _, id in ipairs(l) do
      local o = scenetree.findObjectById(id)
      if o then o:delete() end
    end
  end
  S = nil
end

return M
