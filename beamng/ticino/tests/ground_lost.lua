-- Loaded by tests/sim_stream.lua (PROF): core_terrain gives the heights of the .ter the terrain block names, as the game does.
-- CUT="n": the first n .ter files are written half (a full disk). LOST="n": the first n swaps leave no ground in the game.
local terwin = require('ticino/terwin')
local cut, lost = tonumber(os.getenv('CUT') or '0'), tonumber(os.getenv('LOST') or '0')
local write, tb, swaps, half = terwin.writeParts, scenetree.findObject('theTerrain'), 0, 0
terwin.writeParts = function(p, parts, y)
  if cut > 0 and p:find('%.ter$') then
    cut = cut - 1
    local t = {}
    for i = 1, math.floor(#parts / 2) do t[i] = parts[i] end
    parts = t
  end
  return write(p, parts, y)
end
local set = tb.setField
tb.setField = function(o, k, i, v)
  if k == 'terrainFile' then
    swaps = swaps + 1
    local f = assert(io.open(v, 'rb'), 'no file: ' .. v)
    if f:seek('end') < 9 + 3 * 1024 * 1024 then half = half + 1 end
    f:close()
  end
  return set(o, k, i, v)
end
local function height(p)
  if swaps <= lost or not tb.f.terrainFile then return nil end
  local c = math.floor((p.x - tb.pos.x) / 1.5 + 0.5)
  local r = math.floor((p.y - tb.pos.y) / 1.5 + 0.5)
  local f = assert(io.open(tb.f.terrainFile, 'rb'))
  f:seek('set', 5 + 2 * (r * 1024 + c))
  local s = f:read(2)
  f:close()
  return 150 + (s:byte(1) + 256 * s:byte(2)) / 65535 * 3500
end
core_terrain = { getTerrainHeight = height }
function FARPROF()
  return string.format('ground: %d swaps, %d of a half file, ground %s', swaps, half, swaps > lost and 'there' or 'lost')
end
