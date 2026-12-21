-- gcpace.lua under plain luajit: a fake collector whose heap grows each frame and whose full collection the "engine"
-- runs past 1.33 x the base. With pacing the incremental steps keep the heap under the trigger while driving; with the
-- game paused a provoked collection runs. python tests/luajit.py tests/gcpace_test.lua
package.path = 'mod/lua/ge/extensions/?.lua;' .. package.path
local G = require('ticino/gcpace')
local heap, live, now = 100000, 100000, 0
local engineFulls, drivingFulls = 0, 0
local driving = true
G.setClock(function() return now end)
G.setBallast(function(n) heap = heap + n / 1024; return {} end)
G.setCollector(function(op, n)
  if op == 'count' then return heap end
  if op == 'step' then
    heap = math.max(live, heap - 400)   -- a step frees some garbage
    now = now + 0.0002
    return heap <= live                 -- cycle finished
  end
end)
local base = heap
for f = 1, 20000 do
  now = now + 1 / 60
  driving = not (f % 3000 > 2800)       -- paused now and then
  heap = heap + 120                     -- garbage of the frame
  if f % 100 == 0 then live = live + 50 end
  -- the engine: a full collection past its trigger
  if heap > base * 1.33 then
    heap, base = live, live
    engineFulls = engineFulls + 1
    if driving then drivingFulls = drivingFulls + 1 end
  end
  G.update(now, not driving)
end
local s = G.status()
print(string.format('engine fulls %d (driving %d), paced frames %d, provoked %d', engineFulls, drivingFulls, s.paceFrames, s.provoked))
assert(drivingFulls == 0, 'a full collection while driving')
G.PACE, G.PROVOKE = false, false
print('ok')
