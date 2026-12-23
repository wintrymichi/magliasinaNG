-- Terrain audit of tests/sim_stream.lua (CHECK=1): what the TerrainBlocks and the far ground show, frame by frame.
--   1. at most one TerrainBlock drawn is made or placed in a frame (the physics block counts while it is drawn);
--   2. the ground at the car and NEAR m round it is drawn real terrain (from the first jump on, paused or not);
--   3. the physics block is under the car, with EDGE m to spare;
--   4. no far tile is hidden where no real ground is drawn (a hole), and once the grid stands no far tile is drawn over it
--      (at its rim: only sunk);
--   5. every .ter that comes in holds the zone's heights and materials (its corners, middle and random samples against
--      the block files), and in the pieces' own base colours the map belongs to that piece.
-- The time the grid was incomplete and the car's smallest margin inside the physics block are printed.
return function(E)
  local stream, objs, car = E.stream, E.objs, E.car
  local cfg = jsonDecode(readFile('/levels/ticino/stream.json'))
  local sq, ox, oy, cell = cfg.square, cfg.origin[1], cfg.origin[2], cfg.cell
  local NEAR, EDGE = 200, 20
  local bad, nBad, now = {}, 0, 0
  local rim = 0
  local changed, maxDrawn, places, made = TER_EARLY, 0, 0, 0
  local minReal, incomplete, physFrames, drivenFrames = 1e9, 0, 0, 0
  local function fail(what) nBad = nBad + 1; bad[what] = (bad[what] or 0) + 1
    if bad[what] <= 3 then print(string.format('  frame %d (car %.0f, %.0f): %s', now, car.x, car.y, what)) end end

  local blocks, matsOf = {}, {}
  local function raw(gx, gy)          -- height (2 bytes) and material name of global sample gx, gy
    local B = cfg.block
    local bx, by = math.floor(gx / B), math.floor(gy / B)
    local k = bx .. '_' .. by
    if blocks[k] == nil then
      local f = io.open('/levels/ticino/blocks/terrain/t_' .. k .. '.bin', 'rb')
      blocks[k] = f and f:read('*a') or false
      if f then f:close() end
    end
    local d = blocks[k]
    if not d then return '\0\0', cfg.materials[1] end
    local i = (gy - by * B) * B + gx - bx * B
    local l = d:byte(2 * B * B + i + 1)
    return d:sub(2 * i + 1, 2 * i + 2), l == 255 and 'hole' or cfg.materials[l + 1]
  end

  local function readTer(o)
    local f = io.open(o.f.terrainFile, 'rb')
    if not f then fail('the .ter of ' .. o.name .. ' does not exist'); return end
    local d = f:read('*a')
    f:close()
    local W = d:byte(2) + 256 * d:byte(3)
    local names, p = {}, 6 + 3 * W * W
    local n = d:byte(p); p = p + 4
    for i = 1, n do local l = d:byte(p); names[i] = d:sub(p + 1, p + l); p = p + 1 + l end
    if p ~= #d + 1 then fail('.ter of the wrong length') end
    local wx = math.floor((o.pos.x - ox) / sq + 0.5)
    local wy = math.floor((o.pos.y - oy) / sq + 0.5)
    o.ter = { wx = wx, wy = wy, W = W }
    matsOf[o] = names
    for i = 1, 40 do
      local c = i == 1 and 0 or i == 2 and W - 1 or math.random(0, W - 1)
      local r = i == 1 and 0 or i == 2 and W - 1 or math.random(0, W - 1)
      local h, m = raw(wx + c, wy + r)
      local at = 6 + 2 * (r * W + c)
      if d:sub(at, at + 1) ~= h then fail('wrong height in the .ter of ' .. (o.name == 'theTerrain' and 'the window' or 'a piece')) break end
      local l = d:byte(6 + 2 * W * W + r * W + c)
      local got = l == 255 and 'hole' or (names[l + 1] or '?'):gsub('__%w+$', '')
      if got ~= m then fail('wrong material in a .ter: ' .. got .. ' for ' .. m) break end
    end
    if o.name ~= 'theTerrain' then
      for _, nm in ipairs(names) do
        local m = nm:find('__') and scenetree.findObject('ticinoTer_' .. nm)
        if nm:find('__') and not m then fail('a material of a piece does not exist: ' .. nm) end
        if m and nm:find('__p') then
          if not m.f.baseColorBaseTex:find('pbase_') or not FS:fileExists(m.f.baseColorBaseTex) then
            fail('a piece without its own base map') end
          if tonumber(m.f.baseColorBaseTexSize) ~= W then fail('base map size is not the piece') end
          m.usedBy = m.usedBy or o
          if m.usedBy ~= o then fail('two pieces share a base map') end
        end
      end
    end
  end

  TER_CHANGED = function(o, what) changed[#changed + 1] = o; if what == 'make' and o.name ~= 'theTerrain' then made = made + 1 end end
  for _, o in ipairs(changed) do if o.name ~= 'theTerrain' then made = made + 1 end end
  local function drawn(o) return o.render ~= false and not o.hidden end
  local function inside(o, x, y, m, loose)
    local t = o.ter
    if not t then return false end
    local x0, y0 = ox + t.wx * sq + m, oy + t.wy * sq + m
    local w = (loose and t.W or t.W - 1) * sq - 2 * m   -- N samples are N - 1 squares: the last strip is no ground
    return x >= x0 and y >= y0 and x <= x0 + w and y <= y0 + w
  end

  local function frame(n, t)
    now = n
    for _, o in ipairs(changed) do readTer(o) end
    local nd = 0
    for _, o in ipairs(changed) do if drawn(o) then nd = nd + 1 end; if o.name ~= 'theTerrain' then places = places + 1 end end
    if n > 1 then maxDrawn = math.max(maxDrawn, nd) end
    if nd > (tonumber(os.getenv('MAXDRAWN') or '') or 1) and n > 1 then fail(nd .. ' drawn blocks changed in one frame') end
    changed = {}
    local ter, phys = {}, nil
    for _, o in pairs(objs) do
      if o.cls == 'TerrainBlock' then
        if o.name == 'theTerrain' then phys = o end
        if drawn(o) and o.ter then ter[#ter + 1] = o end
      end
    end
    if n < 2 or not phys.ter then return end
    -- loose: the window's own last strip counts as ground for the far tiles beside it (so it has always been: a slit of
    -- 1.5 m on its north and east sides, over the far tile's skirt)
    local function real(x, y, loose) for _, o in ipairs(ter) do if inside(o, x, y, 0, loose and o == phys) then return true end end return false end
    for a = 0, 15 do
      for _, r in ipairs({ 0, NEAR / 2, NEAR }) do
        if (stream.status().window and phys.ter.W >= 1024 or r == 0) and not real(car.x + r * math.cos(a * math.pi / 8), car.y + r * math.sin(a * math.pi / 8)) then
          fail('no real ground drawn near the car')
        end
      end
    end
    -- the seams: a line of points every 0.7 m over 400 m through the car, both ways, moved a little every frame
    if n % 20 == 0 then
      local miss = 0
      for i = -285, 285 do
        local d = i * 0.7 + (n % 7) * 0.1
        if not real(car.x + d, car.y) or not real(car.x, car.y + d) then miss = miss + 1 end
      end
      if miss > 0 and phys.ter.W >= 1024 then fail('a slit in the ground round the car') end
    end
    if not inside(phys, car.x, car.y, EDGE) then fail('the car at the edge of the physics block') end
    local px, py = car.x - ox - phys.ter.wx * sq, car.y - oy - phys.ter.wy * sq
    local w = (phys.ter.W - 1) * sq
    minReal = math.min(minReal, px, py, w - px, w - py)
    local ps = stream.status().pieces
    local pieces = type(ps) == 'table'
    if not E.paused() then
      drivenFrames = drivenFrames + 1
      if pieces and ps.placed < ps.count then incomplete = incomplete + 1 end
      if pieces and ps.physicsDrawn then physFrames = physFrames + 1 end
    end
    -- the far tiles (their names hold the tile)
    for _, o in pairs(objs) do
      local a, b = (o.f.shapeName or ''):match('/f_(%-?%d+)_(%-?%d+)%.')
      if not a then a, b = (o.f.shapeName or ''):match('/l0_(%-?%d+)_(%-?%d+)%.') end
      if a then
        local all, any = true, false
        for _, dx in ipairs({ 0.0005, 0.25, 0.48, 0.52, 0.75, 0.9995 }) do
          for _, dy in ipairs({ 0.0005, 0.25, 0.48, 0.52, 0.75, 0.9995 }) do
            local r = real(ox + (a + dx) * cell * sq, oy + (b + dy) * cell * sq, true)
            all, any = all and r, any or r
          end
        end
        if o.hidden and not all then fail('a far tile hidden over a hole') end
        if any and not o.hidden and pieces and not ps.physicsDrawn and ps.placed == ps.count and (E.calm or 0) > 6 then
          if all then fail('a far tile drawn over the pieces')
          else
            rim = math.max(rim, 1)
            if o.pos.z > -1 then fail('a far tile at the rim not sunk') end
          end
        elseif not any and o.pos.z ~= 0 then fail('a far tile sunk with no terrain over it') end
      end
    end
    E.calm = pieces and ps.placed == ps.count and (E.calm or 0) + 1 or 0
  end

  local function done()
    local ps = stream.status().pieces
    print(string.format('terrain: %d placements of pieces (%d blocks made), at most %d drawn block changed a frame, car at least '
      .. '%.0f m inside the physics block', places, made, maxDrawn, minReal))
    if type(ps) == 'table' then
      if rim == 0 then fail('no tile at the rim: the audit saw nothing') end
      print(string.format('pieces: %d of %d placed, %d material copies, %d failed; driving %d frames: grid incomplete in %d, '
        .. 'physics block drawn in %d', ps.placed, ps.count, ps.materials, ps.fails, drivenFrames, incomplete, physFrames))
      if ps.placed ~= ps.count then fail('the grid never got complete') end
    end
    print(nBad == 0 and 'TERRAIN OK' or ('TERRAIN FAILED (' .. nBad .. ')'))
  end
  return { frame = frame, done = done }
end
