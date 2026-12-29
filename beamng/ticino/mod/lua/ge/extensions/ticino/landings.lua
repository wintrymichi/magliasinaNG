-- Where the car can stand near any point of the M map (module of ticino_worldmap, not an extension of its own): reads
-- levels/ticino/map/landings.bin, a free lane about every 40 m along every road of Ticino (landings.py, which says how the
-- file looks). The nearest one to a touch on the map is where the car goes.

local M = {}

M.FILE = '/levels/ticino/map/landings.bin'
M.HEAD = 22                 -- bytes before the table
M.REC = 7                   -- bytes a point

local byte, floor = string.byte, math.floor
local data, hdr, broken = nil, nil, false

local function u16(s, i) local a, b = byte(s, i, i + 1) return a + 256 * b end
local function u32(s, i) local a, b, c, d = byte(s, i, i + 3) return a + 256 * (b + 256 * (c + 256 * d)) end
local function i32(s, i) local v = u32(s, i) return v >= 2147483648 and v - 4294967296 or v end

function M.load(s)
  data, hdr = nil, nil
  if type(s) ~= 'string' or #s < M.HEAD or s:sub(1, 4) ~= 'TML1' then return false end
  local h = { x0 = i32(s, 5), y0 = i32(s, 9), cell = u16(s, 13), nx = u16(s, 15), ny = u16(s, 17), n = u32(s, 19) }
  h.tab = 23
  h.base = h.tab + 4 * (h.nx * h.ny + 1)
  if #s < h.base - 1 + M.REC * h.n then return false end
  data, hdr = s, h
  return true
end

-- The file read once, true when it is there
function M.ready()
  if hdr then return true end
  if broken then return false end
  local ok, res = pcall(function() return M.load(readFile and readFile(M.FILE)) end)
  if not (ok and res) then broken = true end
  return hdr ~= nil
end

function M.forget() data, hdr, broken = nil, nil, false end

-- The point nearest to (x, y): { x, y, z, h (heading, radians from east), d (metres away) }, or nil. Rings of cells round the touch, until none
-- farther out can hold a nearer one.
function M.nearest(x, y)
  if not hdr then return nil end
  local h, best, bd = hdr, nil, math.huge
  local ci, cj = floor((x - h.x0) / h.cell), floor((y - h.y0) / h.cell)
  local far = math.max(math.abs(ci), math.abs(ci - h.nx + 1), math.abs(cj), math.abs(cj - h.ny + 1))
  local ex = math.min(x - h.x0 - ci * h.cell, h.x0 + (ci + 1) * h.cell - x, y - h.y0 - cj * h.cell, h.y0 + (cj + 1) * h.cell - y)
  for r = 0, far do
    if r > 0 and (r - 1) * h.cell + ex > bd then break end
    for j = math.max(cj - r, 0), math.min(cj + r, h.ny - 1) do
      local step = (j == cj - r or j == cj + r or r == 0) and 1 or 2 * r
      for i = ci - r, ci + r, step do
        if i >= 0 and i < h.nx then
          local c, ox, oy = j * h.nx + i, h.x0 + i * h.cell, h.y0 + j * h.cell
          local e = u32(data, h.tab + 4 * (c + 1)) - 1
          for k = u32(data, h.tab + 4 * c), e do
            local p = h.base + M.REC * k
            local dx, dy = ox + u16(data, p) / 10 - x, oy + u16(data, p + 2) / 10 - y
            local d = math.sqrt(dx * dx + dy * dy)
            if d < bd then bd, best = d, p end
          end
        end
      end
    end
  end
  if not best then return nil end
  -- (the point's place again from its cell: the record holds only the offset)
  local k, lo, hi = (best - h.base) / M.REC, 0, h.nx * h.ny - 1
  while lo < hi do
    local m = floor((lo + hi + 1) / 2)
    if u32(data, h.tab + 4 * m) <= k then lo = m else hi = m - 1 end
  end
  return { x = h.x0 + (lo % h.nx) * h.cell + u16(data, best) / 10, y = h.y0 + floor(lo / h.nx) * h.cell + u16(data, best + 2) / 10,
           z = u16(data, best + 4) / 10, h = byte(data, best + 6) / 256 * 2 * math.pi, d = bd }
end

return M
