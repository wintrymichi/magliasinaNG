-- Ticino streaming: the terrain window and its base colour maps, put together from the zone's blocks.
-- No game API except file reading (io.open in the game resolves level paths, also inside the mod's zip):
-- tests/test_lua.py runs it outside the game and compares the result with blocks.window_ter.
--
-- Blocks (beamng/ticino/blocks.py): blocks/terrain/t_<bx>_<by>.bin = B*B uint16 heights then B*B uint8 layers, rows
-- from the south; blocks/base/<key>_<bx>_<by>.rgb = (B/P)^2 RGB pixels, rows from the south. The window: W*W samples
-- from sample (wx, wy), as a version 9 .ter; its base maps W/P pixels a side, PNG rows from the NORTH.

local png = require('ticino/png')

local M = {}

local sub, rep, concat = string.sub, string.rep, table.concat
local byte, char = string.byte, string.char
local unpack = unpack or table.unpack

M.CACHE_BLOCKS = 16          -- blocks kept in memory (heights + layers, 4.9 MB each at 1280)

M.READ_BYTES = 262144        -- a block is read in pieces of this size, the frame given back between them: ~3 ms each out of
                             -- a zip (4.9 MB in one go: 20-56 ms, Lugano 2026-12-23)

local function readAll(path, yieldFn)
  local f = io.open(path, 'rb')
  if not f then return nil end
  local s
  if yieldFn then
    local t = {}
    while true do
      yieldFn()
      local p = f:read(M.READ_BYTES)
      if not p then break end
      t[#t + 1] = p
    end
    s = concat(t)
  else s = f:read('*a') end
  f:close()
  return s
end
M.readAll = readAll

-- A cache of block files: key -> string (nil when the block is missing: outside the zone)
local Cache = {}
Cache.__index = Cache

function M.newCache(dir, max)
  return setmetatable({ dir = dir, max = max or M.CACHE_BLOCKS, data = {}, order = {}, misses = 0 }, Cache)
end

function Cache:get(name, yieldFn)
  local d = self.data[name]
  if d ~= nil then return d or nil end
  self.misses = self.misses + 1
  d = readAll(self.dir .. name, yieldFn) or false
  if self.data[name] ~= nil then return self.data[name] or nil end    -- read by someone else in the frames between
  self.data[name] = d
  self.order[#self.order + 1] = name
  while #self.order > self.max do
    local old = table.remove(self.order, 1)
    self.data[old] = nil
  end
  return d or nil
end

-- Forget the blocks that were not there: the Ticino server may have put them there since.
function Cache:dropMissing()
  for i = #self.order, 1, -1 do
    local name = self.order[i]
    if self.data[name] == false then
      self.data[name] = nil
      table.remove(self.order, i)
    end
  end
end

-- Rows of a W-wide window from sample origin (wx, wy): for each row r (0 = south), the byte string of the samples
-- wx .. wx + W - 1 of global row wy + r, from blocks of B samples whose row strings are `itemSize` bytes a sample,
-- starting at byte `offset` of the block file. fill: the bytes of one missing sample.
local function windowRows(cache, prefix, B, W, wx, wy, itemSize, offset, fill, rowOrder, yield)
  local out = {}
  local rowBytes = B * itemSize
  local nr = W
  for i = 0, nr - 1 do
    local r = rowOrder == 'north' and (nr - 1 - i) or i
    local gy = wy + r
    local by = math.floor(gy / B)
    local br = gy - by * B
    local parts = {}
    local c = 0
    while c < W do
      local gx = wx + c
      local bx = math.floor(gx / B)
      local bc = gx - bx * B
      local k = math.min(B - bc, W - c)
      local s = cache:get(prefix .. bx .. '_' .. by .. '.' .. (itemSize == 3 and 'rgb' or 'bin'))
      if s then
        local a = offset + br * rowBytes + bc * itemSize + 1
        parts[#parts + 1] = sub(s, a, a + k * itemSize - 1)
      else
        parts[#parts + 1] = rep(fill, k)
      end
      c = c + k
    end
    out[i + 1] = concat(parts)
    if yield and i % 128 == 127 then yield() end
  end
  return out
end

-- The window .ter (version 9) as a list of strings (written one by one: writeParts), or as one string (join).
function M.terParts(cache, cfg, wx, wy, yield)
  local B, W = cfg.block, cfg.window
  local parts = { string.char(9), string.char(W % 256, math.floor(W / 256) % 256, math.floor(W / 65536) % 256, 0) }
  for _, r in ipairs(windowRows(cache, 't_', B, W, wx, wy, 2, 0, '\0\0', 'south', yield)) do parts[#parts + 1] = r end
  for _, r in ipairs(windowRows(cache, 't_', B, W, wx, wy, 1, 2 * B * B, '\0', 'south', yield)) do parts[#parts + 1] = r end
  local mats = cfg.materials
  local n = #mats
  parts[#parts + 1] = string.char(n % 256, math.floor(n / 256) % 256, 0, 0)
  for _, m in ipairs(mats) do parts[#parts + 1] = string.char(#m) .. m end
  return parts
end

function M.ter(cache, cfg, wx, wy, yield)
  return concat(M.terParts(cache, cfg, wx, wy, yield))
end

-- The window's base colour map of texture `key` as PNG parts (rows from the north, as the level's maps).
function M.basePngParts(cache, cfg, key, wx, wy, yield)
  local P = cfg.basePx
  local B, W = cfg.block / P, cfg.window / P
  local rows = windowRows(cache, key .. '_', B, W, wx / P, wy / P, 3, 0, '\128\128\128', 'north', yield)
  return png.parts(rows, W, W, yield)
end

function M.basePng(cache, cfg, key, wx, wy, yield)
  return concat(M.basePngParts(cache, cfg, key, wx, wy, yield))
end

-- A block cache that gives the frame back (yieldFn) after every block it had to read: a 4.9 MB terrain block took
-- 20-50 ms, a move read 2-4 of them in one frame (150-230 ms frames in the highway test)
function M.yieldingCache(cache, yieldFn)
  return { get = function(_, name)
    local misses = cache.misses
    local d = cache:get(name, yieldFn)
    if cache.misses ~= misses then yieldFn() end
    return d
  end }
end

-- Only the layer rows of a window, at the places terParts gives them (parts[W + 3 + row from the south])
function M.layerParts(cache, cfg, wx, wy, yield)
  local B, W = cfg.block, cfg.window
  local parts = {}
  for r, s in ipairs(windowRows(cache, 't_', B, W, wx, wy, 1, 2 * B * B, '\0', 'south', yield)) do parts[W + 2 + r] = s end
  return parts
end

-- The same out of a finished .ter of that window (the helper's, a loose file): no block to read. Only the rows that
-- combinedRows looks at, one every basePx.
function M.terLayers(path, cfg, yieldFn)
  local W, P = cfg.window, cfg.basePx
  local f = assert(io.open(path, 'rb'))
  local parts = {}
  f:seek('set', 5 + 2 * W * W)
  for r = 0, W - 1 do
    local s = f:read(W)
    if not s or #s ~= W then f:close() error('short .ter: ' .. path) end
    if r % P == math.floor(P / 2) then parts[W + 3 + r] = s end
    if yieldFn and r % 128 == 127 then yieldFn() end
  end
  f:close()
  return parts
end

-- One map whose every pixel comes from the base map of the material under its centre sample (layers: terParts or
-- layerParts of the same window). layerKey: terrain material -> its streamed map. A material without a streamed map
-- (the forest floors, concrete, banks: tiling textures) gives its pixels its own colour (stream.json baseFlat: the mean
-- of its texture); up to 2026-11-01 they took the first map, the asphalt's light grey: white patches over every wood
-- from San Salvatore. A base without baseFlat keeps that old way. Rows from the north, cfg.window / cfg.basePx pixels.
function M.combinedRows(cache, cfg, layerKey, layers, wx, wy, yieldFn)
  local P, W = cfg.basePx, cfg.window
  local Wp = W / P
  local half = math.floor(P / 2)
  local ycache = M.yieldingCache(cache, yieldFn)
  local keyRows, keyIdx = {}, {}
  for i, key in ipairs(cfg.baseTextures) do
    keyRows[i] = windowRows(ycache, key .. '_', cfg.block / P, Wp, wx / P, wy / P, 3, 0, '\128\128\128', 'north', yieldFn)
    keyIdx[key] = i
  end
  local lk, flat = {}, {}
  local bf = cfg.baseFlat or {}
  for li, name in ipairs(cfg.materials or {}) do
    local key = layerKey[name]
    local c = bf[name]
    if key and keyIdx[key] then lk[li - 1] = keyIdx[key]
    elseif c then flat[li - 1] = string.char(c[1], c[2], c[3])
    else lk[li - 1] = 1 end
  end
  local out = {}
  for i = 0, Wp - 1 do
    local rs = Wp - 1 - i
    local lrow = layers[W + 3 + rs * P + half]
    local buf = {}
    for x = 0, Wp - 1 do
      local l = lrow:byte(x * P + half + 1)
      local f = flat[l]
      if f then
        buf[x + 1] = f
      else
        local src = keyRows[lk[l] or 1][i + 1]
        buf[x + 1] = src:sub(3 * x + 1, 3 * x + 3)
      end
    end
    out[i + 1] = concat(buf)
    if i % 32 == 31 then yieldFn() end
  end
  return out
end

-- An image of n x n RGB pixels with a border of one more pixel (rows: n + 2 strings of (n + 2) * 3 bytes) drawn f times
-- larger, bilinear between the pixel centres: n * f rows of n * f pixels. The border makes two maps side by side meet
-- without a step.
function M.enlarge(rows, n, f, yieldFn)
  local out, N = {}, n * f
  local cols = {}                                    -- source column (0-based, in the bordered image) and weight
  for o = 0, N - 1 do
    local p = (o + 0.5) / f + 0.5
    local i = math.floor(p)
    cols[o] = { i, p - i }
  end
  local dec = {}
  local function row(i)
    local d = dec[i]
    if not d then
      d = { byte(rows[i + 1], 1, -1) }
      dec[i], dec[i - 2] = d, nil
    end
    return d
  end
  local mix, buf = {}, {}
  for o = 0, N - 1 do
    local i, w = cols[o][1], cols[o][2]
    local a, b = row(i), row(i + 1)
    for k = 1, (n + 2) * 3 do mix[k] = a[k] + (b[k] - a[k]) * w end
    local parts, m = {}, 0
    for x = 0, N - 1 do
      local c, v = cols[x][1] * 3, cols[x][2]
      for k = 1, 3 do
        m = m + 1
        buf[m] = math.floor(mix[c + k] + (mix[c + 3 + k] - mix[c + k]) * v + 0.5)
      end
      if m >= 192 or x == N - 1 then                 -- string.char takes a few hundred arguments at most
        parts[#parts + 1] = char(unpack(buf, 1, m))
        m = 0
      end
    end
    out[o + 1] = concat(parts)
    if yieldFn and o % 16 == 15 then yieldFn() end
  end
  return out
end

-- The combined base map of a window drawn at `px` pixels a side (the texture set's base slot; the engine wants every base
-- map that size): enlarged when the window has fewer. Returns the rows from the north and their number.
function M.baseAt(tcache, bcache, cfg, layerKey, wx, wy, px, yieldFn)
  local P, n = cfg.basePx, cfg.window / cfg.basePx
  local f = math.floor((px or 0) / n)
  if f <= 1 then
    return M.combinedRows(bcache, cfg, layerKey, M.layerParts(M.yieldingCache(tcache, yieldFn), cfg, wx, wy, yieldFn),
      wx, wy, yieldFn), n
  end
  local c = setmetatable({ window = cfg.window + 2 * P }, { __index = cfg })
  local layers = M.layerParts(M.yieldingCache(tcache, yieldFn), c, wx - P, wy - P, yieldFn)
  return M.enlarge(M.combinedRows(bcache, c, layerKey, layers, wx - P, wy - P, yieldFn), n, f, yieldFn), n * f
end

-- The .ter parts of a small block with only the materials it uses: a block binds the textures of every material its
-- file lists. rename(name) gives the material's name in the file. Layer 255 (a hole) stays.
function M.leanTerParts(cache, cfg, wx, wy, rename, yieldFn)
  local W = cfg.window
  local parts = M.terParts(cache, cfg, wx, wy, yieldFn)
  local used, mats, map, same = {}, {}, {}, true
  for li = 0, #cfg.materials - 1 do
    local ch = char(li)
    for r = W + 3, 2 * W + 2 do
      if parts[r]:find(ch, 1, true) then used[li] = true break end
    end
    if used[li] then
      mats[#mats + 1] = rename(cfg.materials[li + 1])
      map[ch] = char(#mats - 1)
      same = same and #mats - 1 == li
    end
  end
  if yieldFn then yieldFn() end
  if not same then
    for r = W + 3, 2 * W + 2 do
      parts[r] = parts[r]:gsub('.', map)
      if yieldFn and r % 32 == 0 then yieldFn() end
    end
  end
  if #mats == 0 then mats[1] = rename(cfg.materials[1]) end      -- a block of holes only
  for i = #parts, 2 * W + 3, -1 do parts[i] = nil end
  parts[#parts + 1] = char(#mats % 256, math.floor(#mats / 256), 0, 0)
  for _, m in ipairs(mats) do parts[#parts + 1] = char(#m) .. m end
  return parts, mats
end

function M.writeFile(path, data)
  local f, err = io.open(path, 'wb')
  if not f then return false, err end
  f:write(data)
  f:close()
  return true
end

-- Write a list of strings to a file, calling yield between them (a 12 MB window in one write took ~40 ms).
function M.writeParts(path, parts, yield)
  local f, err = io.open(path, 'wb')
  if not f then return false, err end
  for i, p in ipairs(parts) do
    f:write(p)
    if yield and i % 64 == 0 then yield() end
  end
  f:close()
  return true
end

return M
