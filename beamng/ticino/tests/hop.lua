-- Loaded by tests/sim_stream.lua (PROF): a car with a height, and what the physics has round it. HOP_Z="z,z": the height it
-- is put at by each TELEPORT (nil: on the terrain, which is at 300 m here). FLOOR="1": a tunnel floor under every place.
-- LAZY="1": core_terrain is made at its first use, as the game's extensions are. NOTERRAIN="1": it is not there at all.
-- RAY="nil" or a number: what castRayStatic gives. FALL="z": the car is at that height 100 frames after the start, no jump.
-- Fails when the game goes on with a collision cell within 40 m of the car that the physics has not.
local OX, OY, SIZE, NEED = -7230, -4731, 64, 40
local floor, max = math.floor, math.max
local zs = {}
for v in (os.getenv('HOP_Z') or ''):gmatch('[^,]+') do zs[#zs + 1] = tonumber(v) or 300 end
local z, lx, ly, paused, bad, frames, physics, lifted = 300, nil, nil, false, 0, 0, {}, 0

local sim, sta, reload = getPlayerVehicle, simTimeAuthority.pause, be.reloadCollision
simTimeAuthority.pause = function(p) paused = p; sta(p) end
be.reloadCollision = function(...)
  reload(...)
  physics = {}
  local d = require('ticino/objects')
  for k in pairs(d._colLive()) do physics[k] = true end
end
function quatFromDir() return { x = 0, y = 0, z = 0, w = 1 } end
local terrain = { getTerrainHeight = function() return 300 end }
if os.getenv('LAZY') then
  local mt = getmetatable(_G) or {}
  local old = mt.__index
  mt.__index = function(t, k)
    if k == 'core_terrain' then return terrain end
    if type(old) == 'function' then return old(t, k) end
    return old and old[k]
  end
  setmetatable(_G, mt)
elseif not os.getenv('NOTERRAIN') then
  core_terrain = terrain
end
be.getSurfaceHeightBelow = function() return 300 end
function castRayStatic(_, _, len)
  local ray = os.getenv('RAY')
  if ray then return tonumber(ray) end
  return os.getenv('FLOOR') and 1.5 or len
end

local function missing(x, y)
  for b = floor((y - NEED - OY) / SIZE), floor((y + NEED - OY) / SIZE) do
    for a = floor((x - NEED - OX) / SIZE), floor((x + NEED - OX) / SIZE) do
      local x0, y0 = OX + a * SIZE, OY + b * SIZE
      local ex, ey = max(x0 - x, 0, x - x0 - SIZE), max(y0 - y, 0, y - y0 - SIZE)
      if ex * ex + ey * ey < NEED * NEED and not physics[a .. '_' .. b] then return true end
    end
  end
end

function getPlayerVehicle()
  local p = sim():getPosition()
  if lx and (p.x - lx) ^ 2 + (p.y - ly) ^ 2 > 1600 then
    if zs[1] then z = table.remove(zs, 1) end
  elseif lx and not paused then                       -- (the frame of the teleport itself is before the streamer's turn)
    frames = frames + 1
    if frames == 100 and os.getenv('FALL') then z = tonumber(os.getenv('FALL')) end
    if missing(p.x, p.y) then bad = bad + 1 end
  end
  lx, ly = p.x, p.y
  return { getPosition = function() return vec3(p.x, p.y, z) end,
           getDirectionVector = function() return vec3(1, 0, 0) end,
           setPositionRotation = function(_, _, _, h) z = h; lifted = lifted + 1 end }
end
function FARPROF()
  return string.format('hop: %d frames driven, %d with a cell missing, car lifted %d times, z %.0f', frames, bad, lifted, z)
end
