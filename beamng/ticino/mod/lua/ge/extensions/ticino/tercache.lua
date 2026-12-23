-- Ticino streaming: the game's cache of cooked terrain textures (<user>/temp/art/terrainMaterialCache/<HASH>.dds).
-- The game makes one BC7 file of every terrain material's maps (colour + ao; roughness + height + normal) and takes the
-- file of the cache instead when it is there, newer than its sources and of the texture set's size. HASH is the XXH64 of
-- the source paths one after the other, as written in the material (36 of 36 names in our logs of 2026-12-23). So the
-- window's base colour map, cooked by bc7.lua or the helper in the frames before the move, is put here under its name
-- and the frame of the move has nothing to cook (43-48 ms). The naming rule: BeamNG.Earth server/terraincache.py (MIT).
-- tests/test_tercache.py.
local bit = require('bit')
local bxor, rol, shr = bit.bxor, bit.rol, bit.rshift
local byte = string.byte

local M = {}

-- lower case, as the files on disk (Earth): on native Linux the case counts
M.DIR = '/temp/art/terrainmaterialcache/'

local P1, P2, P3 = 0x9E3779B185EBCA87ULL, 0xC2B2AE3D27D4EB4FULL, 0x165667B19E3779F9ULL
local P4, P5 = 0x85EBCA77C2B2AE63ULL, 0x27D4EB2F165667C5ULL

local function u32(s, i)
  local a, b, c, d = byte(s, i, i + 3)
  return a + b * 256 + c * 65536 + d * 16777216
end
local function u64(s, i) return u32(s, i) + u32(s, i + 4) * 0x100000000ULL end
local function round(acc, v) return rol(acc + v * P2, 31) * P1 end

-- XXH64 of a string, seed 0, as 16 lower case hex digits (the log prints them in upper case)
function M.hash(s)
  local n, i, h = #s, 1, nil
  if n >= 32 then
    local a, b, c, d = P1 + P2, P2, 0ULL, 0ULL - P1
    while i + 31 <= n do
      a, b, c, d = round(a, u64(s, i)), round(b, u64(s, i + 8)), round(c, u64(s, i + 16)), round(d, u64(s, i + 24))
      i = i + 32
    end
    h = rol(a, 1) + rol(b, 7) + rol(c, 12) + rol(d, 18)
    for _, v in ipairs({ a, b, c, d }) do h = bxor(h, round(0ULL, v)) * P1 + P4 end
  else h = P5 + 0ULL end
  h = h + n
  while i + 7 <= n do h = rol(bxor(h, round(0ULL, u64(s, i))), 27) * P1 + P4; i = i + 8 end
  if i + 3 <= n then h = rol(bxor(h, u32(s, i) * P1), 23) * P2 + P3; i = i + 4 end
  while i <= n do h = rol(bxor(h, byte(s, i) * P5), 11) * P1; i = i + 1 end
  h = bxor(h, shr(h, 33)) * P2
  h = bxor(h, shr(h, 29)) * P3
  h = bxor(h, shr(h, 32))
  return bit.tohex(h, 16)
end

function M.colourFile(colour, ao) return M.DIR .. M.hash(colour .. colour .. colour .. ao) .. '.dds' end
function M.packFile(rough, height, normal) return M.DIR .. M.hash(rough .. height .. normal .. normal) .. '.dds' end

local function read(p)
  local f = io.open(p, 'rb')
  if not f then return nil end
  local s = f:read('*a')
  f:close()
  return s
end
M.read = read

-- The finished colour map `data` of the PNG at game path png, for every ao map of aos. The PNG has to be on disk already
-- (the game wants the cache file newer). Returns the files made; an error when one cannot be written.
function M.put(png, aos, data)
  if FS and not FS:directoryExists(M.DIR) then FS:directoryCreate(M.DIR, true) end
  local out = {}
  local ok, err = pcall(function()
    for _, ao in ipairs(aos) do
      local p = M.colourFile(png, ao)
      out[#out + 1] = p
      local f = assert(io.open(p, 'wb'))
      local okw, e = f:write(data)
      f:close()
      assert(okw, e)
      assert(read(p) == data, 'not written whole: ' .. p)  -- (and the antivirus' look at a new file is paid here)
    end
  end)
  if not ok then                        -- half a file must not stay: the game would take it
    for _, p in ipairs(out) do pcall(function() FS:removeFile(p) end) end
    error(err, 0)
  end
  return out
end

function M.name(p) return p:match('([^/\\]+)$'):lower() end

-- the files in the cache now, as a set of names (diagnostics: a folder of ~1000 files)
function M.names()
  local out = {}
  local ok, l = pcall(function() return FS:findFiles(M.DIR, '*.dds', 0, true, false) end)
  for _, p in ipairs(ok and l or {}) do out[M.name(p)] = true end
  return out
end

-- The cache files of the level's terrain materials (t: main.materials.json decoded), each once. streamed: the names of
-- the materials whose base colour is the window's map (that one is left out).
function M.levelFiles(t, streamed)
  local out, seen = {}, {}
  local function add(p) if not seen[p] then seen[p] = true; out[#out + 1] = p end end
  for _, m in pairs(t) do
    if type(m) == 'table' and m.class == 'TerrainMaterial' then
      for _, s in ipairs({ 'Detail', 'Macro', 'Base' }) do
        local function g(c) return m[c .. s .. 'Tex'] or '' end
        if g('baseColor') ~= '' and not (s == 'Base' and streamed[m.internalName]) then add(M.colourFile(g('baseColor'), g('ao'))) end
        if g('normal') ~= '' then add(M.packFile(g('roughness'), g('height'), g('normal'))) end
      end
    end
  end
  table.sort(out)
  return out
end

return M
