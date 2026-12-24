-- Ticino: the way the car will most likely take, for the collision cells along it (objects.COL_ROAD_M).
--
-- The roads are the minimap's (map/roads.bin, minimap.lua): lines cut into 512 m cells, with no graph. The way starts
-- on the line next to the car that runs as the car goes, follows it, and at its end takes the line that goes on
-- straightest. No line there, or no roads at all: nil, and the caller lays its cells straight ahead as before.
local minimap = require('ticino/minimap')

local M = {}

M.START_M = 12              -- the car's line is no farther than this ...
M.START_COS = 0.7           -- ... and its direction within 45 degrees of the car's, one way or the other
M.JOIN_M = 4                -- a line's end this near another line is a junction with it
M.TURN_COS = -0.2           -- at a line's end no sharper turn than this (~100 degrees)
M.LOOK_M = 6                -- a line's direction at a junction: towards its point this far on

local sqrt = math.sqrt

-- The nearest place on the piece q (its n points at q.t[q.p + 1] ...) to (x, y): distance squared, segment
local function nearest(q, x, y)
  local best, at = 1e18, nil
  local t, p = q.t, q.p
  local ax, ay = t[p + 1], t[p + 2]
  for k = 1, q.n - 1 do
    local bx, by = t[p + 2 * k + 1], t[p + 2 * k + 2]
    local dx, dy = bx - ax, by - ay
    local l2 = dx * dx + dy * dy
    local u = l2 > 0 and ((x - ax) * dx + (y - ay) * dy) / l2 or 0
    u = u < 0 and 0 or u > 1 and 1 or u
    local ex, ey = ax + u * dx - x, ay + u * dy - y
    local d = ex * ex + ey * ey
    if d < best then best, at = d, k end
    ax, ay = bx, by
  end
  return best, at
end

-- The direction of the piece q from (x, y) going to its points i, i + s, ...: a unit vector, or nil at its end
local function heading(q, x, y, i, s)
  local dx, dy, d
  while i >= 1 and i <= q.n do
    dx, dy = q.t[q.p + 2 * i - 1] - x, q.t[q.p + 2 * i] - y
    d = sqrt(dx * dx + dy * dy)
    if d >= M.LOOK_M then break end
    i = i + s
  end
  if not d or d < 1 then return nil end
  return dx / d, dy / d
end

-- The points from (x, y) along the piece q (its points i, i + s, ...) for at most len metres, each given to add; the
-- length left, the last point and the direction there
local function follow(q, x, y, i, s, len, add, vertex)
  local ux, uy = 0, 0
  while len > 0 and i >= 1 and i <= q.n do
    local bx, by = q.t[q.p + 2 * i - 1], q.t[q.p + 2 * i]
    local d = sqrt((bx - x) ^ 2 + (by - y) ^ 2)
    if d > 0.05 then
      ux, uy = (bx - x) / d, (by - y) / d
      if d > len then return 0, x + ux * len, y + uy * len, ux, uy, add(x + ux * len, y + uy * len) end
      len, x, y = len - d, bx, by
      add(x, y)
      if vertex and len > 0 then vertex(x, y, q) end
    end
    i = i + s
  end
  return len, x, y, ux, uy
end

-- The way from (x, y), the car going in the direction (dx, dy) (a unit vector): a flat list x1, y1, x2, y2, ... of len
-- metres, and with branch > 0 the first branch metres of the other roads of its junctions too. nil: no road here.
function M.along(x, y, dx, dy, len, branch)
  local Q = {}
  minimap.pieces(x, y, len + 20, function(t, p, n) Q[#Q + 1] = { t = t, p = p, n = n } end)
  local cur, seg, best = nil, nil, M.START_M * M.START_M
  for _, q in ipairs(Q) do
    local d, k = nearest(q, x, y)
    if d < best then
      local ex, ey = q.t[q.p + 2 * k + 1] - q.t[q.p + 2 * k - 1], q.t[q.p + 2 * k + 2] - q.t[q.p + 2 * k]
      local l = sqrt(ex * ex + ey * ey)
      local c = l > 0 and (ex * dx + ey * dy) / l or 0
      if math.abs(c) >= M.START_COS then best, cur, seg = d, q, { k = k, s = c > 0 and 1 or -1 } end
    end
  end
  if not cur then return nil end
  local out = {}
  local function add(a, b) out[#out + 1] = a; out[#out + 1] = b end
  -- the roads that end at a point of the way: their first metres
  local done = {}
  local function vertex(a, b, on)
    for _, q in ipairs(Q) do
      if q ~= on and not done[q] then
        for e = 0, 1 do
          local i = e == 0 and 1 or q.n
          local ex, ey = q.t[q.p + 2 * i - 1], q.t[q.p + 2 * i]
          if (ex - a) ^ 2 + (ey - b) ^ 2 < M.JOIN_M * M.JOIN_M then
            done[q] = true
            follow(q, ex, ey, i, e == 0 and 1 or -1, branch, add)
          end
        end
      end
    end
  end
  local i, s = seg.s > 0 and seg.k + 1 or seg.k, seg.s
  local ux, uy = dx, dy
  while true do
    local a, b
    len, x, y, a, b = follow(cur, x, y, i, s, len, add, branch > 0 and vertex or nil)
    if a ~= 0 or b ~= 0 then ux, uy = a, b end
    if len <= 0 then break end
    -- the line ends here: the straightest of the others that pass
    local bc, nxt, ni, ns = M.TURN_COS, nil, nil, nil
    local others = {}
    for _, q in ipairs(Q) do
      if q ~= cur then
        local d, k = nearest(q, x, y)
        if d < M.JOIN_M * M.JOIN_M then
          for w = -1, 1, 2 do
            local from = w > 0 and k + 1 or k
            local hx, hy = heading(q, x, y, from, w)
            if hx then
              others[#others + 1] = { q, from, w }
              local c = hx * ux + hy * uy
              if c > bc then bc, nxt, ni, ns = c, q, from, w end
            end
          end
        end
      end
    end
    if not nxt then break end
    if branch > 0 then
      for _, o in ipairs(others) do
        if o[1] ~= nxt or o[3] ~= ns then follow(o[1], x, y, o[2], o[3], branch, add) end
      end
    end
    cur, i, s = nxt, ni, ns
  end
  return out, len
end

return M
