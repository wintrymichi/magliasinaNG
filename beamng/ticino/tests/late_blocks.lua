-- Loaded by tests/sim_stream.lua (PROF): an old Ticino server. It serves the files, but its terrain blocks come BLOCKS_AT seconds
-- after each jump's request, and its own windows have the built size (no "W" in the manifest), so the game cannot take them.
local at, wait = tonumber(os.getenv('BLOCKS_AT') or '5'), tonumber(os.getenv('WAIT_MS') or '200')
local stream = require('ticino/stream')
stream.SERVE_WAIT_MS = wait
local DIR, open, exists = '/temp/ticino/helper/', io.open, FS.fileExists
local now, frames, asked, tb = 0, 0, {}, scenetree.findObject('theTerrain')
os.execute('mkdir -p "' .. arg[1] .. '/temp/ticino/helper"')
local update = stream.onUpdate
stream.onUpdate = function(dt, ...)
  now, frames = now + dt, frames + 1
  return update(dt, ...)
end
local function hidden(p)
  local key = p:match('/blocks/terrain/t_(.-)%.bin$') or p:match('/blocks/base/.-_(%d+_%d+)%.rgb$')
  if not key then return false end
  asked[key] = asked[key] or now
  return now - asked[key] < at
end
local function fake(text)
  local p = arg[1] .. '/temp/ticino/helper/fake'
  local f = open(p, 'wb')
  f:write(text)
  f:close()
  return open(p, 'rb')
end
io.open = function(p, mode)
  if p == DIR .. 'alive.json' then return fake('{"t":' .. os.time() .. ',"pid":1,"serve":true,"root":"/levels/ticino/"}') end
  if p == DIR .. 'ready.json' then return fake('{"gen":1,"near":[],"far":[]}') end
  if p:sub(1, #DIR + 2) == DIR .. 'r_' then return fake('{"ter":"/levels/ticino/stream.json"}') end
  if hidden(p) then return nil end
  return open(p, mode)
end
FS.fileExists = function(s, p)
  if p:sub(1, #DIR + 2) == DIR .. 'r_' then return true end
  return not hidden(p) and exists(s, p)
end
-- samples at height 0 in every .ter given to the terrain block
local set, zeros = tb.setField, {}
tb.setField = function(o, k, i, v)
  if k == 'terrainFile' then
    local f = assert(open(v, 'rb'))
    f:seek('set', 5)
    local n = 0
    for _ = 1, 1024 do
      local row = f:read(2048)
      if row == ('\0'):rep(2048) then n = n + 1 end
    end
    f:close()
    zeros[#zeros + 1] = n
  end
  return set(o, k, i, v)
end
function FARPROF() return 'empty rows of each window: ' .. table.concat(zeros, ' ') end
