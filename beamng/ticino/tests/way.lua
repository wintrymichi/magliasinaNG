-- Outside the game: way.lua on made-up roads, and the collision cells along them (objects.COL_ROAD_M).
local here = arg and arg[0] and arg[0]:gsub('[^/]*$', '') or 'tests/'
package.path = here .. '../mod/lua/ge/extensions/?.lua;' .. package.path
local LOG = {}
function log(_, _, m) LOG[#LOG + 1] = m end
local minimap, way = require('ticino/minimap'), require('ticino/way')

-- the roads: flat pieces class, n, x, y, ...
local roads = {}
local function road(...) roads[#roads + 1] = { ... } end
minimap.ready = function() return #roads > 0 end
minimap.pieces = function(x, y, r, fn)
  for _, p in ipairs(roads) do fn(p, 0, #p / 2) end
end
local function reach(out, x, y, r)                      -- does the way pass within r of (x, y)?
  for i = 1, #out, 2 do if (out[i] - x) ^ 2 + (out[i + 1] - y) ^ 2 <= r * r then return true end end
  return false
end

-- a road east, cut at x 100 (a cell border of the file); it bends north at 200, 0; a side road south at 100 and one that
-- leaves the end of the bend to the east
road(0, 0, 50, 0, 100, 0)
road(100, 0, 150, 0, 200, 0, 200, 50, 200, 100)
road(100, -2, 100, -50, 100, -100)
road(200, 100, 200, 150, 200, 400)
road(203, 100, 250, 100, 400, 100)
local out, left = way.along(20, 2, 1, 0, 300, 0)
assert(left == 0 and reach(out, 200, 0, 1) and reach(out, 200, 100, 1), 'round the bend')
assert(reach(out, 200, 120, 3) and not reach(out, 250, 100, 20), 'straight on at the junction')
assert(not reach(out, 100, -50, 20), 'no side road asked for')
out = way.along(20, 2, 1, 0, 300, 50)
assert(reach(out, 100, -50, 3) and reach(out, 250, 100, 5), 'the first metres of the side roads')
assert(not reach(out, 100, -100, 20) and not reach(out, 400, 100, 60), 'and no more of them')
-- the other way: from the bend back to the west, the lines followed from their ends
out = way.along(200, 60, 0, -1, 200, 0)
assert(reach(out, 200, 0, 1) and reach(out, 60, 0, 11), 'backwards along the lines')
-- the end of the road: what there is of it
out, left = way.along(60, 0, -1, 0, 300, 0)
assert(reach(out, 0, 0, 1) and left > 230, 'the road ends')
-- no road: across it, far from it
assert(way.along(50, 1, 0, 1, 200, 50) == nil and way.along(50, 40, 1, 0, 200, 50) == nil, 'no road here')
-- a roundabout: once round, and the roads that leave it
roads = {}
road(0, 0, 40, 0, 40, 40, 0, 40, 0, 0)
road(42, 40, 200, 40)
out, left = way.along(5, 0, 1, 0, 1000, 50)
assert(left > 800 and reach(out, 0, 40, 1) and reach(out, 92, 40, 1), 'a ring')

-- the cells: along the bend with COL_ROAD_M, straight on without a road; an error turns it off and is logged once
function readFile() return nil end
local objects = require('ticino/objects')
objects.COL_ROAD_M = 200
roads = {}
road(0, 0, 100, 0, 100, 200)
assert(#objects.roadAhead(10, 0, { 1, 0 }) > 0, 'the points for the cells')
roads = {}
assert(objects.roadAhead(10, 0, { 1, 0 }) == nil and #LOG == 0, 'no roads file: straight ahead, as before')
minimap.ready = function() error('broken') end
assert(objects.roadAhead(10, 0, { 1, 0 }) == nil and objects.roadAhead(10, 0, { 1, 0 }) == nil and #LOG == 1, 'one line')
print('way ok')
