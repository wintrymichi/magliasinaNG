-- The HUD minimap's roads in the level ticino (module of ticino_worldmap, not an extension of its own).
--
-- The stock minimap (ui/apps/minimap/roads.lua drawRoads) draws the links of the game's AI map, map.getMap(). The
-- streamer keeps that map empty in Ticino (stream.AI_MAP false: the 57k AI roads cost seconds and ~1 GB of Lua heap),
-- so the minimap was an empty grey disc everywhere (PC, 2026-12-21). Here drawRoads is replaced, while the level ticino
-- runs, by one that draws the roads of levels/ticino/map/roads.bin (worldmap.py minimap_roads: every AI road of all
-- Ticino, cut into 512 m cells) round the camera, with the stock line call, widths and colours.
-- The way in (replace ui_apps_minimap_roads.drawRoads, the line call and its arguments) is BeamNG.Earth's
-- (c) 2026 TecnaGamer, MIT licence (github.com/TecnaGamer/BeamNG.Earth, beamngEarth/minimaproads.lua).
--
-- File (little endian): "TMR1", float64 x0, float64 y0, float32 cell, uint16 nx, uint16 ny, uint32 offsets[nx*ny+1],
-- then per cell its pieces: uint8 class (1 road, 2 low, 3 lowest), uint16 n, n x (uint16 x, uint16 y) decimetres from
-- the cell's corner + OFF_DM.

local M = {}

M.FILE = '/levels/ticino/map/roads.bin'
M.OFF_DM = 10000
M.MAX_CELLS = 256           -- decoded cells kept (each a few kB of Lua numbers)

local byte, floor = string.byte, math.floor
local data, hdr = nil, nil  -- the file and its header ({x0, y0, cell, nx, ny, tab, base})
local cache, cacheN = {}, 0 -- cell index -> flat list {class, n, x1, y1, ..., class, n, ...}
local orig, wrap, holder = nil, nil, nil
local broken = false
local route = nil           -- the drive to show (worldmap.lua): flat list x1, y1, x2, y2, ... in metres

local function u16(s, i) local a, b = byte(s, i, i + 1) return a + 256 * b end
local function u32(s, i) local a, b, c, d = byte(s, i, i + 3) return a + 256 * (b + 256 * (c + 256 * d)) end

-- IEEE float64 / float32 from little-endian bytes (no ffi: 0.40.4's ffi.cast of a Lua string is unreliable, CLAUDE.md)
local function f64(s, i)
  local b = { byte(s, i, i + 7) }
  local sign = b[8] >= 128 and -1 or 1
  local e = (b[8] % 128) * 16 + floor(b[7] / 16)
  local m = b[7] % 16
  for k = 6, 1, -1 do m = m * 256 + b[k] end
  if e == 0 then return sign * m * 2 ^ -1074 end
  return sign * (1 + m / 2 ^ 52) * 2 ^ (e - 1023)
end
local function f32(s, i)
  local a, b, c, d = byte(s, i, i + 3)
  local sign = d >= 128 and -1 or 1
  local e = (d % 128) * 2 + floor(c / 128)
  local m = (c % 128) * 65536 + b * 256 + a
  if e == 0 then return sign * m * 2 ^ -149 end
  return sign * (1 + m / 2 ^ 23) * 2 ^ (e - 127)
end

-- Pure: the header of a roads.bin string, or nil.
function M.parse(s)
  if type(s) ~= 'string' or #s < 28 or s:sub(1, 4) ~= 'TMR1' then return nil end
  local h = { x0 = f64(s, 5), y0 = f64(s, 13), cell = f32(s, 21), nx = u16(s, 25), ny = u16(s, 27), tab = 29 }
  h.base = h.tab + 4 * (h.nx * h.ny + 1)
  if #s < h.base - 1 then return nil end
  return h
end

-- Pure: the pieces of cell c (0-based j * nx + i) as a flat list {class, n, x1, y1, ..., class, n, ...} in metres.
function M.decode(s, h, c)
  local a = u32(s, h.tab + 4 * c)
  local b = u32(s, h.tab + 4 * (c + 1))
  local out = {}
  local cx = h.x0 + (c % h.nx) * h.cell - M.OFF_DM / 10
  local cy = h.y0 + floor(c / h.nx) * h.cell - M.OFF_DM / 10
  local i, e = h.base + a, h.base + b
  while i < e do
    local cls, n = byte(s, i), u16(s, i + 1)
    i = i + 3
    out[#out + 1] = cls
    out[#out + 1] = n
    for _ = 1, n do
      out[#out + 1] = cx + u16(s, i) / 10
      out[#out + 1] = cy + u16(s, i + 2) / 10
      i = i + 4
    end
  end
  return out
end

function M.load(text)
  cache, cacheN = {}, 0
  data = text
  hdr = M.parse(text)
  return hdr ~= nil
end

local function cellPieces(c)
  local t = cache[c]
  if not t then
    if cacheN >= M.MAX_CELLS then cache, cacheN = {}, 0 end
    t = M.decode(data, hdr, c)
    cache[c] = t
    cacheN = cacheN + 1
  end
  return t
end

-- Pure (with the file loaded): calls line(x1, y1, x2, y2, class) for every segment of the cells meeting the square of
-- half size r round (x, y). Returns the number of segments.
function M.each(x, y, r, line)
  if not hdr then return 0 end
  local n = 0
  local i0, i1 = floor((x - r - hdr.x0) / hdr.cell), floor((x + r - hdr.x0) / hdr.cell)
  local j0, j1 = floor((y - r - hdr.y0) / hdr.cell), floor((y + r - hdr.y0) / hdr.cell)
  for j = math.max(j0, 0), math.min(j1, hdr.ny - 1) do
    for i = math.max(i0, 0), math.min(i1, hdr.nx - 1) do
      local t = cellPieces(j * hdr.nx + i)
      local k = 1
      while k <= #t do
        local cls, np = t[k], t[k + 1]
        local p = k + 2
        for q = 0, np - 2 do
          local a = p + 2 * q
          line(t[a], t[a + 1], t[a + 2], t[a + 3], cls)
          n = n + 1
        end
        k = p + 2 * np
      end
    end
  end
  return n
end

-- The roads for way.lua, read once: true when they are there (the level's worldmap may have read them already)
function M.ready()
  if hdr then return true end
  if broken then return false end
  local ok, res = pcall(function() return M.load(readFile and readFile(M.FILE)) end)
  if not (ok and res) then broken = true end
  return hdr ~= nil
end

-- fn(t, p, n) for every piece of the cells meeting the square of half size r round (x, y): its n points at t[p + 1] ...
function M.pieces(x, y, r, fn)
  if not hdr then return end
  local i0, i1 = floor((x - r - hdr.x0) / hdr.cell), floor((x + r - hdr.x0) / hdr.cell)
  local j0, j1 = floor((y - r - hdr.y0) / hdr.cell), floor((y + r - hdr.y0) / hdr.cell)
  for j = math.max(j0, 0), math.min(j1, hdr.ny - 1) do
    for i = math.max(i0, 0), math.min(i1, hdr.nx - 1) do
      local t = cellPieces(j * hdr.nx + i)
      local k = 1
      while k <= #t do
        fn(t, k + 1, t[k + 1])
        k = k + 2 + 2 * t[k + 1]
      end
    end
  end
end

-- The drive that is on (a flat list of points), or nil
function M.setRoute(pts) route = pts and #pts >= 4 and pts or nil end
function M.route() return route end

-- Pure: calls line(x1, y1, x2, y2) for the route's segments whose box comes within r of (x, y); returns how many
function M.eachRoute(x, y, r, line)
  local n = 0
  if not route then return n end
  local x1, y1 = route[1], route[2]
  for k = 3, #route - 1, 2 do
    local x2, y2 = route[k], route[k + 1]
    if math.min(x1, x2) <= x + r and math.max(x1, x2) >= x - r and math.min(y1, y2) <= y + r and math.max(y1, y2) >= y - r then
      line(x1, y1, x2, y2)
      n = n + 1
    end
    x1, y1 = x2, y2
  end
  return n
end

-- ui_apps_minimap_roads.drawRoads's replacement (its arguments)
local function draw(p, radius, td, debugSettings, camPos, scale, dpi)
  local utils = rawget(_G, 'ui_apps_minimap_utils')
  -- td is a userdata in the game (TextureDrawPrimitiveRegistry), a table in the tests: with type(td) == 'table' here
  -- the stock function drew its empty AI map in every frame, with no error (PC 2026-12-23). Our own errors: hook's pcall
  if not (hdr and utils and (type(td) == 'table' or type(td) == 'userdata') and td.lineRoundEndWithBackground and camPos) then
    return orig(p, radius, td, debugSettings, camPos, scale, dpi)
  end
  local set = utils.getStyleColorSet()[utils.getDefaultStyleColorSet()]
  local colours = { set.color, set.colorLow, set.colorLowest }
  local bg = utils.colors.roadBgTransparentBlack
  local xx, xy, yx, yy, ox, oy = utils.getWorldToMapTransform()
  local layers = require('ui/apps/minimap/layers')
  local fg, lbg = layers.ROADS_FG, layers.ROADS_BG
  local lineFn = td.lineRoundEndWithBackground
  dpi = dpi or 1
  local w = 2 / ((scale or 1) + 1e-10) * dpi
  local wb = w + 2 * dpi
  M.each(camPos.x, camPos.y, radius or 300, function(x1, y1, x2, y2, cls)
    lineFn(td, x1, y1, x2, y2, w, wb, colours[cls] or colours[1], bg, xx, xy, yx, yy, ox, oy, fg, lbg)
  end)
  -- the drive over them, wider; a fault here ends the drive's line, never the roads
  if route then
    local ok, err = pcall(function()
      local col = color(31, 163, 107, 255)
      M.eachRoute(camPos.x, camPos.y, radius or 300, function(x1, y1, x2, y2)
        lineFn(td, x1, y1, x2, y2, 2.2 * w, 2.2 * w + 2 * dpi, col, bg, xx, xy, yx, yy, ox, oy, fg, lbg)
      end)
    end)
    if not ok then
      route = nil
      log('W', 'ticino', 'minimap: the drive is not drawn: ' .. tostring(err))
    end
  end
  if p and type(p) == 'table' and p.add then p:add('Roads') end
end

-- Every check in the level ticino (worldmap.onUpdate): the file read once, drawRoads replaced (again when the minimap's
-- module was loaded anew). Returns true when ours draws.
function M.hook()
  if broken then return false end
  if not hdr then
    local text = readFile and readFile(M.FILE)
    if not M.load(text) then
      broken = true
      log('W', 'ticino', 'minimap: no roads file ' .. M.FILE .. ' (the stock minimap stays)')
      return false
    end
    log('I', 'ticino', string.format('minimap roads: %d x %d cells of %.0f m', hdr.nx, hdr.ny, hdr.cell))
  end
  local mr = rawget(_G, 'ui_apps_minimap_roads')
  if not mr or type(mr.drawRoads) ~= 'function' then return false end
  if mr.drawRoads == wrap and holder == mr then return true end
  orig, holder = mr.drawRoads, mr
  wrap = function(...)
    local ok, err = pcall(draw, ...)
    if not ok then
      log('E', 'ticino', 'minimap roads draw: ' .. tostring(err) .. ' (the stock minimap from now on)')
      broken = true
      if holder and holder.drawRoads == wrap then holder.drawRoads = orig end
      return orig(...)
    end
  end
  mr.drawRoads = wrap
  return true
end

function M.unhook()
  if holder and wrap and holder.drawRoads == wrap then holder.drawRoads = orig end
  orig, wrap, holder = nil, nil, nil
  data, hdr, cache, cacheN, broken, route = nil, nil, {}, 0, false, nil
end

function M.status()
  return { loaded = hdr ~= nil, hooked = wrap ~= nil and holder ~= nil and holder.drawRoads == wrap, broken = broken,
           cells = cacheN }
end

return M
