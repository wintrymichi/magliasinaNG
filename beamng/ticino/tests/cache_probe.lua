-- PROF file of sim_stream.lua for test_tercache.py: at each swap, does the game's cache hold the cooked map of the PNG the
-- materials name, newer than it? Prints a line at the end.
local tercache = require('ticino/tercache')
local moves, good, helped, last = 0, 0, 0, nil
local AO = '/levels/ticino/art/terrains/w/t_white_ao.png'
local create = createObject
local mats = {}
function createObject(cls)
  local o = create(cls)
  if cls == 'TerrainMaterial' then
    o.f.aoBaseTex = AO
    o.setField = function(self, k, _, v)
      self.f[k] = v
      if k == 'baseColorBaseTex' and v ~= last then
        last = v
        moves = moves + 1
        if v:find('/helper/', 1, true) then helped = helped + 1 end
        local png, dds = tercache.read(v), tercache.read(tercache.colourFile(v, AO))
        if png and dds and #dds == 87556 and dds:sub(1, 4) == 'DDS ' then good = good + 1 end
      end
    end
  end
  mats[#mats + 1] = o
  return o
end
os.execute('mkdir -p "' .. arg[1] .. tercache.DIR .. '"')
local popen = io.popen
function FARPROF()
  local n = 0
  local p = popen('ls "' .. arg[1] .. tercache.DIR .. '"')
  for _ in p:lines() do n = n + 1 end
  p:close()
  return string.format('cache probe: %d moves, %d good, %d by the helper, %d left', moves, good, helped, n)
end
