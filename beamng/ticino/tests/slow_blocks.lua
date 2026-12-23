-- PROF file of sim_stream.lua for test_tercache.py: reading a block costs what it does out of a zip on the PC, 11 ms a MB
-- (Lugano 2026-12-23: 4.9 MB = 56 ms), here a wait after every read.
dofile((arg[0]:gsub('[^/]*$', '')) .. 'cache_probe.lua')
local open = io.open
io.open = function(p, mode)
  local f, err = open(p, mode)
  if not f or not p:find('/blocks/', 1, true) then return f, err end
  return { close = function() f:close() end, seek = function(_, ...) return f:seek(...) end, read = function(_, n)
    local s = f:read(n)
    local t = os.clock() + (s and #s or 0) * 11e-9
    while os.clock() < t do end
    return s
  end }
end
