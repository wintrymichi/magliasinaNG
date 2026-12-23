-- Ticino streaming: a BC7 (sRGB) DDS with all its mipmaps from RGB rows, for the window's base colour map.
-- The game cooks every new base colour PNG into such a file (temp/art/terrainMaterialCache, 256 x 256, 9 mipmaps,
-- DXGI 99) inside the frame that draws the terrain first: 43-48 ms in one frame at each window move (PC 2026-12-23).
-- Made here a few blocks at a time in the frames before the move (yield). Only BC7 mode 6: one line of colours a block,
-- 16 steps, 7 bits + 1 an end; plenty for a map of 6 m a pixel.
-- No game API; tests/test_bc7.py decodes its files with PIL.

local bit = require('bit')
local bor, lshift, rshift, band = bit.bor, bit.lshift, bit.rshift, bit.band
local byte, char, floor, sqrt = string.byte, string.char, math.floor, math.sqrt

local M = {}

local function u32(v) return char(band(v, 255), band(rshift(v, 8), 255), band(rshift(v, 16), 255), rshift(v, 24)) end

function M.header(w, h, mips)
  local function n(...)
    local t = { ... }
    for i = 1, #t do t[i] = u32(t[i]) end
    return table.concat(t)
  end
  return 'DDS ' .. n(124, 0xA1007, h, w, w * h, 1, mips) .. string.rep('\0', 44)
    .. n(32, 4) .. 'DX10' .. n(0, 0, 0, 0, 0) .. n(0x401008, 0, 0, 0, 0)
    .. n(99, 3, 0, 1, 0)
end

local PR, PG, PB, T = {}, {}, {}, {}
for i = 1, 16 do PR[i], PG[i], PB[i], T[i] = 0, 0, 0, 0 end

-- the 7 bits of an end whose last bit is 1 (so that alpha is 255)
local function q7(v)
  v = floor((v - 1) / 2 + 0.5)
  return v < 0 and 0 or v > 127 and 127 or v
end

-- the block in PR, PG, PB (16 pixels, rows from the top)
local function block()
  local mr, mg, mb = 0, 0, 0
  for i = 1, 16 do mr, mg, mb = mr + PR[i], mg + PG[i], mb + PB[i] end
  mr, mg, mb = mr / 16, mg / 16, mb / 16
  local rr, rg, rb, gg, gb, bb = 0, 0, 0, 0, 0, 0
  for i = 1, 16 do
    local r, g, b = PR[i] - mr, PG[i] - mg, PB[i] - mb
    rr, rg, rb, gg, gb, bb = rr + r * r, rg + r * g, rb + r * b, gg + g * g, gb + g * b, bb + b * b
  end
  -- the main direction of the 16 colours (power iteration from the column of the largest variance)
  local x, y, z
  if rr >= gg and rr >= bb then x, y, z = rr, rg, rb elseif gg >= bb then x, y, z = rg, gg, gb else x, y, z = rb, gb, bb end
  for _ = 1, 4 do
    local l = sqrt(x * x + y * y + z * z)
    if l < 1e-6 then x, y, z = 0, 0, 0 break end
    x, y, z = x / l, y / l, z / l
    x, y, z = rr * x + rg * y + rb * z, rg * x + gg * y + gb * z, rb * x + gb * y + bb * z
  end
  local l = sqrt(x * x + y * y + z * z)
  if l > 1e-6 then x, y, z = x / l, y / l, z / l end
  local lo, hi = 1e9, -1e9
  for i = 1, 16 do
    local t = (PR[i] - mr) * x + (PG[i] - mg) * y + (PB[i] - mb) * z
    T[i] = t
    if t < lo then lo = t end
    if t > hi then hi = t end
  end
  local r0, g0, b0 = q7(mr + lo * x), q7(mg + lo * y), q7(mb + lo * z)
  local r1, g1, b1 = q7(mr + hi * x), q7(mg + hi * y), q7(mb + hi * z)
  local s = hi - lo > 1e-6 and 15 / (hi - lo) or 0
  -- the first pixel's index has 3 bits: below 8, or the ends change places
  local flip = floor((T[1] - lo) * s + 0.5) > 7
  if flip then r0, g0, b0, r1, g1, b1 = r1, g1, b1, r0, g0, b0 end
  local a, b = 1, 0                       -- the second end's last bit
  for i = 1, 16 do
    local k = floor((T[i] - lo) * s + 0.5)
    if flip then k = 15 - k end
    if i == 1 then a = bor(a, lshift(k, 1))
    elseif i <= 8 then a = bor(a, lshift(k, 4 * (i - 1)))
    else b = bor(b, lshift(k, 4 * (i - 9))) end
  end
  return u32(bor(0x40, lshift(r0, 7), lshift(r1, 14), lshift(g0, 21), lshift(g1, 28)))
    .. u32(bor(rshift(g1, 4), lshift(b0, 3), lshift(b1, 10), lshift(127, 17), lshift(127, 24), lshift(1, 31)))
    .. u32(a) .. u32(b)
end

-- rows: n strings of n * 3 bytes, the top row first, n a power of 2. Returns the file as a list of strings.
function M.parts(rows, n, yield)
  yield = yield or function() end
  local mips, k = 1, n
  while k > 1 do k = k / 2; mips = mips + 1 end
  local out = { M.header(n, n, mips) }
  local px = {}                            -- r, g, b of the level, flat
  for r = 1, n do
    local s = rows[r]
    local o = (r - 1) * n * 3
    for i = 1, n * 3 do px[o + i] = byte(s, i) end
    if r % 16 == 0 then yield() end
  end
  local w = n
  while true do
    for by = 0, w - 1, 4 do
      local line = {}
      for bx = 0, w - 1, 4 do
        for j = 0, 3 do
          local yy = by + j; if yy >= w then yy = yy % w end
          for i = 0, 3 do
            local xx = bx + i; if xx >= w then xx = xx % w end
            local o, q = (yy * w + xx) * 3, j * 4 + i + 1
            PR[q], PG[q], PB[q] = px[o + 1], px[o + 2], px[o + 3]
          end
        end
        line[#line + 1] = block()
      end
      out[#out + 1] = table.concat(line)
      yield()                              -- (PR, PG, PB are filled and used without a yield between)
    end
    if w == 1 then break end
    local h, nx = w / 2, {}
    for yy = 0, h - 1 do
      for xx = 0, h - 1 do
        local a, b, o = (2 * yy * w + 2 * xx) * 3, ((2 * yy + 1) * w + 2 * xx) * 3, (yy * h + xx) * 3
        for c = 1, 3 do nx[o + c] = (px[a + c] + px[a + 3 + c] + px[b + c] + px[b + 3 + c]) / 4 end
      end
      if yy % 16 == 15 then yield() end
    end
    px, w = nx, h
  end
  return out
end

return M
