-- MagliasinaNG: where the frame time of the loading in pieces goes (2026-12-22, for the stutter of the v3.5 nightly).
-- Test tool, NOT in the mod: copy it to <user folder>/lua/ge/extensions/magliaso/streambench.lua for a bench run.
-- A test tool, not part of the map: load it from the console with the car standing still,
--   extensions.load("magliaso_streambench"); magliaso_streambench.run()        (or run(24) for 24 shapes)
-- It turns the streamer off (every far copy shown, every near object deleted), waits, then on N near shapes round the
-- camera, one at a time and with quiet frames between, does each step alone and records the next frames:
--   nop       nothing (the frames after a step that does nothing)
--   dupfar    a second copy of the FAR shape (already in memory): the cost of a scene change alone; deldup deletes it
--   make      the near object made and shown (as the streamer does), cold
--   hidefar   its far copy hidden
--   showfar   the far copy shown again
--   delete    the near object deleted
--   remake    made again at once (is the shape still in memory?)
--   delete2
--   makehid   made HIDDEN (load and registration without drawing)
--   unhide    shown (the first draw alone)
--   nearhide  hidden again, nearshow shown again (what setHidden costs)
--   delete3
--   makedyn   made with dynamic = true, deldyn; makenosh made with castShadows 0 (if the field exists), delnosh
-- Sets: run(12, false, "pieces"), run(12, false, "dyn") (see STEPS_DYN); fps(40) (see M.fps).
-- Results: <user folder>/streambench/<time>.csv (one row a frame) and a summary in the log and in the console
-- (magliaso_streambench.summary()). At the end the streamer is turned on again.
local M = {}
local TAG = "magliaso_streambench"
local DIR = "/levels/magliaso_pura/stream/"
local AFTER = 6        -- frames recorded after a step
local GAP = 10         -- quiet frames between steps
local SETTLE = 150     -- frames after the streamer was turned off

local SKIP = {class = true, persistentId = true, __parent = true, name = true, internalName = true, position = true,
              rotationMatrix = true, scale = true, shapeName = true, collisionType = true, dynamic = true,
              hidden = true, canSave = true}

local function clockFn()
  local hp = rawget(_G, "hptimer")
  if hp then
    local ok, t = pcall(hp)
    if ok and t and t.stopAndReset then
      local acc = 0
      t:stopAndReset()
      return function() acc = acc + t:stopAndReset() return acc end
    end
  end
  return function() return os.clock() * 1000 end
end
local clock = clockFn()

local function fieldStr(v)
  if type(v) == "table" then
    local p = {}
    for i, x in ipairs(v) do p[i] = tostring(x) end
    return table.concat(p, " ")
  elseif type(v) == "boolean" then return v and "1" or "0" end
  return tostring(v)
end

local quatOf = function(m) return extensions.magliaso_stream._quatOf(m) end

local R = nil   -- the run
local F = nil   -- the fps run
local fpsUpdate
local B = nil   -- the bisect run
local bisectUpdate

local function make(e, shape, hidden, opt)
  local o = createObject("TSStatic")
  o:setField("shapeName", 0, shape)
  if e.f then for k, v in pairs(e.f) do if not SKIP[k] then o:setField(k, 0, fieldStr(v)) end end end
  o:setField("collisionType", 0, "None")
  o:setField("dynamic", 0, (opt == "dyn" or opt == "dynhid") and "true" or "false")
  if opt == "inr0" then o.useInstanceRenderData = false end
  if opt == "dynhid" then hidden = true end
  if opt == "noshadow" then
    o:setField("castShadows", 0, "0")
    R.castShadowsField = tostring(o:getField("castShadows", 0))
  end
  o.canSave = false
  local p = e.p
  o:setPosition(vec3(p[1], p[2], p[3]))
  if hidden then o:setHidden(true) end
  o:registerObject("")
  if e.m then o:setPosRot(p[1], p[2], p[3], quatOf(e.m)) end
  if e.k then o:setScale(vec3(e.k[1], e.k[2], e.k[3])) end
  if hidden then o:setHidden(true) end
  R.group:addObject(o)
  return o:getID()
end

local function objs(ids) local t = {} for _, id in ipairs(ids or {}) do t[#t + 1] = scenetree.findObjectById(id) end return t end
local function far(e) return e.n and scenetree.findObject(e.n) or nil end

-- the steps, each a function(e) doing it; returns nothing
local function dup(e)
  local f = far(e)
  if not f then return end
  local o = createObject("TSStatic")
  o:setField("shapeName", 0, f:getField("shapeName", 0))
  o:setField("collisionType", 0, "None")
  o:setField("dynamic", 0, "false")
  o.canSave = false
  local p = e.p
  o:setPosition(vec3(p[1], p[2], p[3] + 0.02))
  o:registerObject("")
  if e.m then o:setPosRot(p[1], p[2], p[3] + 0.02, quatOf(e.m)) end
  if e.k then o:setScale(vec3(e.k[1], e.k[2], e.k[3])) end
  R.group:addObject(o)
  e.dup = o:getID()
end

local STEPS = {
  {"nop", function(e) end},
  {"dupfar", dup},                                 -- a scene change with a shape already in memory (the far copy's)
  {"deldup", function(e) local o = scenetree.findObjectById(e.dup or -1) if o then o:delete() end end},
  {"make", function(e) e.ids = {} for _, s in ipairs(e.s) do e.ids[#e.ids + 1] = make(e, s, false) end end},
  {"hidefar", function(e) local f = far(e) if f then f:setHidden(true) end end},
  {"showfar", function(e) local f = far(e) if f then f:setHidden(false) end end},
  {"delete", function(e) for _, o in ipairs(objs(e.ids)) do o:delete() end e.ids = {} end},
  {"remake", function(e) e.ids = {} for _, s in ipairs(e.s) do e.ids[#e.ids + 1] = make(e, s, false) end end},
  {"delete2", function(e) for _, o in ipairs(objs(e.ids)) do o:delete() end e.ids = {} end},
  {"makehid", function(e) e.ids = {} for _, s in ipairs(e.s) do e.ids[#e.ids + 1] = make(e, s, true) end end},
  {"unhide", function(e) for _, o in ipairs(objs(e.ids)) do o:setHidden(false) end end},
  {"nearhide", function(e) for _, o in ipairs(objs(e.ids)) do o:setHidden(true) end end},
  {"nearshow", function(e) for _, o in ipairs(objs(e.ids)) do o:setHidden(false) end end},
  {"delete3", function(e) for _, o in ipairs(objs(e.ids)) do o:delete() end e.ids = {} end},
  {"makedyn", function(e) e.ids = {} for _, s in ipairs(e.s) do e.ids[#e.ids + 1] = make(e, s, false, "dyn") end end},
  {"deldyn", function(e) for _, o in ipairs(objs(e.ids)) do o:delete() end e.ids = {} end},
  {"makenosh", function(e) e.ids = {} for _, s in ipairs(e.s) do e.ids[#e.ids + 1] = make(e, s, false, "noshadow") end end},
  {"delnosh", function(e) for _, o in ipairs(objs(e.ids)) do o:delete() end e.ids = {} end},
}

-- set "pieces" (run(n, false, "pieces")): what in a load costs. Shapes cut in pieces share their materials and
-- textures: piece 1 alone, then piece 2 alone (its materials are in memory now), then a second object of piece 1's
-- shape while the first is there (the whole resource in memory), then all deleted.
local function mk1(k) return function(e)
  e.ids = e.ids or {}
  if e.s[k] then e.ids[#e.ids + 1] = make(e, e.s[k], false) end
end end
local STEPS_PIECES = {
  {"nop", function(e) end},
  {"piece1", function(e) e.ids = {} mk1(1)(e) end},
  {"piece2", mk1(2)},
  {"dupnear", mk1(1)},
  {"piece3", mk1(3)},
  {"delall", function(e) for _, o in ipairs(objs(e.ids)) do o:delete() end e.ids = {} end},
  {"again1", function(e) e.ids = {} mk1(1)(e) end},
  {"delall2", function(e) for _, o in ipairs(objs(e.ids)) do o:delete() end e.ids = {} end},
}

-- set "dyn" (run(n, false, "dyn")): a load as dynamic = true costs 27 ms, as static about 200 ms. Is a static object
-- cheap once a dynamic one has the shape in memory (as a second static one is, dupnear 9 ms)?
--   inr0      static with useInstanceRenderData = false, delinr0
--   dynload   dynamic, shown; statafter a static one beside it; deldynA the dynamic one deleted (the static one stays)
--   delstat
--   dynhid    dynamic made hidden; statafter2, deldynB, delstat2 as above
--   dynflip   dynamic, then flip: dynamic set false on the same object (setField + postApply), delflip
local function mkAll(opt, key) return function(e)
  e[key] = {}
  for _, s in ipairs(e.s) do e[key][#e[key] + 1] = make(e, s, opt == "dynhid", opt) end
end end
local function delAll(key) return function(e) for _, o in ipairs(objs(e[key])) do o:delete() end e[key] = {} end end
local STEPS_DYN = {
  {"nop", function(e) end},
  {"inr0", mkAll("inr0", "ids")},
  {"delinr0", delAll("ids")},
  {"dynload", mkAll("dyn", "dyn")},
  {"statafter", mkAll(nil, "ids")},
  {"deldynA", delAll("dyn")},
  {"delstat", delAll("ids")},
  {"dynhid", mkAll("dynhid", "dyn")},
  {"statafter2", mkAll(nil, "ids")},
  {"deldynB", delAll("dyn")},
  {"delstat2", delAll("ids")},
  {"dynflip", mkAll("dyn", "ids")},
  {"flip", function(e) for _, o in ipairs(objs(e.ids)) do
      o:setField("dynamic", 0, "false")
      if o.postApply then o:postApply() end
      R.flipField = tostring(o:getField("dynamic", 0))
    end end},
  {"delflip", delAll("ids")},
}

local function pick(n, multi)
  local cam = core_camera.getPosition()
  local fwd = core_camera.getForward and core_camera.getForward() or nil
  local idx = jsonReadFile(DIR .. "index.json")
  local all = {}
  for key in pairs(idx.tiles) do
    local list = jsonReadFile(DIR .. "t_" .. key .. ".json") or {}
    for _, e in ipairs(list) do
      if type(e.s) == "string" then e.s = {e.s} end
      local dx, dy, dz = e.c[1] - cam.x, e.c[2] - cam.y, e.c[3] - cam.z
      local d = math.sqrt(dx * dx + dy * dy + dz * dz)
      local ahead = fwd and (dx * fwd.x + dy * fwd.y) / math.max(d, 1) or 1
      if d > 30 and d < 350 and (not multi or #e.s >= 2) then all[#all + 1] = {e = e, d = d, ahead = ahead} end
    end
  end
  -- in view first, then the nearest
  table.sort(all, function(a, b)
    local va, vb = a.ahead > 0.3, b.ahead > 0.3
    if va ~= vb then return va end
    return a.d < b.d
  end)
  local out = {}
  for i = 1, math.min(n, #all) do out[i] = all[i].e out[i].dist = all[i].d end
  return out
end

local function log2(s) log("I", TAG, s) print(TAG .. ": " .. s) end

-- run(n, paused): n shapes; paused true: the game (physics) paused during the run
function M.run(n, paused, set)
  if R then log2("already running") return end
  n = tonumber(n) or 16
  if paused and simTimeAuthority and simTimeAuthority.pause then simTimeAuthority.pause(true) end
  local wasOn = extensions.magliaso_stream and extensions.magliaso_stream.status().on
  if extensions.magliaso_stream then extensions.magliaso_stream.setEnabled(false) end
  local g = createObject("SimGroup")
  g.canSave = false
  g:registerObject("mgs_bench")
  scenetree.MissionGroup:addObject(g)
  R = {n = n, list = pick(n, set == "pieces"), steps = set == "pieces" and STEPS_PIECES or set == "dyn" and STEPS_DYN or STEPS, i = 1, step = 0, wait = SETTLE, rows = {}, frame = 0, last = nil, label = "settle",
       labelAge = 0, group = g, wasOn = wasOn, t0 = os.time(), paused = paused}
  log2(string.format("%d shapes round the camera; about %d frames", #R.list, SETTLE + #R.list * #R.steps * (AFTER + GAP)))
end

local median
function median(t)
  if #t == 0 then return 0 end
  local c = {}
  for i, v in ipairs(t) do c[i] = v end
  table.sort(c)
  return c[math.floor((#c + 1) / 2)]
end

local function finish()
  local rows, base = R.rows, {}
  for _, r in ipairs(rows) do if r.label == "quiet" then base[#base + 1] = r.dt end end
  local b = median(base)
  -- per step: the worst of its AFTER frames, the extra over the quiet median summed, and the Lua time of the step
  local by = {}
  for _, r in ipairs(rows) do
    if r.step then
      local s = by[r.step] or {worst = {}, extra = {}, lua = {}, cur = nil}
      by[r.step] = s
      if r.age == 0 then
        s.cur = {w = 0, x = 0}
        s.worst[#s.worst + 1] = s.cur
        s.lua[#s.lua + 1] = r.lua or 0
      end
      if s.cur then
        s.cur.w = math.max(s.cur.w, r.dt)
        s.cur.x = s.cur.x + math.max(r.dt - b, 0)
      end
    end
  end
  local lines = {string.format("quiet frame median %.1f ms (%d frames)", b, #base),
                 "step       lua_med  worst_med  worst_max  extra_med  extra_max  (ms; extra = over quiet, all " .. AFTER .. " frames)"}
  for _, st in ipairs(R.steps) do
    local s = by[st[1]]
    if s then
      local w, x = {}, {}
      for i, c in ipairs(s.worst) do w[i], x[i] = c.w, c.x end
      local mw, mx = 0, 0
      for i = 1, #w do mw, mx = math.max(mw, w[i]), math.max(mx, x[i]) end
      lines[#lines + 1] = string.format("%-10s %7.1f  %9.1f  %9.1f  %9.1f  %9.1f", st[1], median(s.lua), median(w), mw,
                                        median(x), mx)
    end
  end
  R.summaryLines = lines
  lines[#lines + 1] = "castShadows field read back: " .. tostring(R.castShadowsField)
  lines[#lines + 1] = "dynamic field after flip: " .. tostring(R.flipField)
  for _, l in ipairs(lines) do log2(l) end
  local path = "/streambench/bench_" .. os.date("%Y%m%d_%H%M%S") .. (R.paused and "_paused" or "") .. (R.steps == STEPS_PIECES and "_pieces" or R.steps == STEPS_DYN and "_dyn" or "") .. ".csv"
  local out = {"frame,dt_ms,label,step,age,entry,lua_ms,pieces,shape,dist,lua_kb"}
  for _, r in ipairs(rows) do
    out[#out + 1] = string.format("%d,%.2f,%s,%s,%s,%s,%.2f,%s,%s,%.0f,%.0f", r.frame, r.dt, r.label, r.step or "",
      r.age or "", r.entry or "", r.lua or 0, r.pieces or "", r.shape or "", r.dist or 0, r.kb or 0)
  end
  local t = table.concat(out, "\n") .. "\n# " .. table.concat(lines, "\n# ") .. "\n"
  writeFile(path, t)
  log2("written " .. path)
  pcall(function() R.group:delete() end)
  local on = R.wasOn
  if R.paused and simTimeAuthority and simTimeAuthority.pause then simTimeAuthority.pause(false) end
  M.last = R
  R = nil
  if on and extensions.magliaso_stream then extensions.magliaso_stream.setEnabled(true) end
end

local function onUpdate()
  if B then return bisectUpdate() end
  if F then return fpsUpdate() end
  if not R then return end
  local now = clock()
  local dt = R.last and now - R.last or 0
  R.last = now
  R.frame = R.frame + 1
  local cur = R.cur
  if R.frame > 1 then
    local row = {frame = R.frame, dt = dt, label = R.label, kb = collectgarbage("count")}
    if cur and R.labelAge < AFTER then
      row.step, row.age, row.entry, row.lua, row.pieces, row.shape, row.dist =
        cur.step, R.labelAge, R.i, R.labelAge == 0 and cur.lua or nil, #cur.e.s, cur.e.s[1], cur.e.dist
    end
    R.rows[#R.rows + 1] = row
  end
  R.labelAge = R.labelAge + 1
  if R.labelAge >= AFTER and R.label ~= "quiet" and R.label ~= "settle" then R.label, R.cur = "quiet", nil end
  if R.wait > 0 then R.wait = R.wait - 1 return end
  -- the next step
  local e = R.list[R.i]
  if not e then return finish() end
  R.step = R.step + 1
  local st = R.steps[R.step]
  if not st then
    R.i, R.step = R.i + 1, 0
    R.wait = GAP
    return
  end
  local t0 = clock()
  local ok, err = pcall(st[2], e)
  local lua = clock() - t0
  if not ok then log("W", TAG, st[1] .. " failed on " .. tostring(e.s[1]) .. ": " .. tostring(err)) end
  R.cur = {step = st[1], e = e, lua = lua}
  R.label, R.labelAge = st[1], 0
  R.wait = AFTER + GAP
  R.last = clock()                     -- the step's own Lua time is in lua_ms, the frames after it in dt
end

-- ------------------------------------------------------------------ bisect: which system makes a scene change cost
-- magliaso_streambench.bisect(): 8 copies of far shapes made and deleted (dupfar/deldup) with the scene as it is, then
-- again after each system is taken out in turn (cumulative): the sun's shadows, DecalRoads with overObjects, all DecalRoads, GroundCover,
-- the Forest, the lights, the SFX emitters, the water, every other TSStatic. Load the level again afterwards (nothing is saved).
local CUTS = {
  {"shadows", function()
      local sky = scenetree.findObject("sunsky")
      if not sky then for _, n in ipairs(scenetree.findClassObjects("ScatterSky") or {}) do sky = scenetree.findObject(n) end end
      if sky then sky:setField("castShadows", 0, "0") if sky.postApply then sky:postApply() end end
    end},
  {"overroads", function() for _, n in ipairs(scenetree.findClassObjects("DecalRoad") or {}) do
      local o = scenetree.findObject(n) if o and tostring(o:getField("overObjects", 0)) == "1" then o:delete() end end end},
  {"allroads", function() for _, n in ipairs(scenetree.findClassObjects("DecalRoad") or {}) do
      local o = scenetree.findObject(n) if o then o:delete() end end end},
  {"groundcover", function() for _, n in ipairs(scenetree.findClassObjects("GroundCover") or {}) do
      local o = scenetree.findObject(n) if o then o:delete() end end end},
  {"forest", function() for _, n in ipairs(scenetree.findClassObjects("Forest") or {}) do
      local o = scenetree.findObject(n) if o then o:setHidden(true) end end end},
  {"lights", function() for _, c in ipairs({"SpotLight", "PointLight"}) do
      for _, n in ipairs(scenetree.findClassObjects(c) or {}) do local o = scenetree.findObject(n) if o then o:delete() end end end end},
  {"sfx", function() for _, n in ipairs(scenetree.findClassObjects("SFXEmitter") or {}) do
      local o = scenetree.findObject(n) if o then o:delete() end end end},
  {"water", function() for _, c in ipairs({"WaterBlock", "River", "WaterPlane"}) do
      for _, n in ipairs(scenetree.findClassObjects(c) or {}) do local o = scenetree.findObject(n) if o then o:setHidden(true) end end end end},
  -- last: every TSStatic of the level but the far copies the test copies (the collision goes with them: car standing)
  {"statics", function()
      local keep = {}
      for _, e in ipairs(B.list) do keep[e.n] = true end
      for _, n in ipairs(scenetree.findClassObjects("TSStatic") or {}) do
        local o = scenetree.findObject(n)
        if o and not keep[n] and not (o.getGroup and o:getGroup() and o:getGroup():getName() == "mgs_bench") then o:delete() end
      end
    end},
}

function M.bisect(n)
  if R or B then log2("already running") return end
  if extensions.magliaso_stream then extensions.magliaso_stream.setEnabled(false) end
  local g = createObject("SimGroup")
  g.canSave = false
  g:registerObject("mgs_bench")
  scenetree.MissionGroup:addObject(g)
  local list = {}
  for _, e in ipairs(pick(40)) do if e.n and #list < (tonumber(n) or 8) then list[#list + 1] = e end end
  B = {list = list, stage = 0, i = 1, op = 0, wait = SETTLE, frame = 0, last = nil, rows = {}, group = g, cur = nil, age = 99}
  R = nil
  log2("bisect: " .. #list .. " shapes, " .. (#CUTS + 1) .. " stages")
end

local function bisectFinish()
  local by, order = {}, {"base"}
  for _, c in ipairs(CUTS) do order[#order + 1] = c[1] end
  for _, r in ipairs(B.rows) do
    if r.age and r.age < AFTER then
      local k = r.stage .. "/" .. r.op
      local t = by[k] or {}
      by[k] = t
      t[r.n] = math.max(t[r.n] or 0, r.dt)
    end
  end
  local quiet = {}
  for _, r in ipairs(B.rows) do if not r.age or r.age >= AFTER then quiet[#quiet + 1] = r.dt end end
  local lines = {string.format("bisect: quiet frame median %.1f ms", median(quiet)),
                 "stage (cumulative)   worst frame after: add median/max   delete median/max   (ms)"}
  for _, st in ipairs(order) do
    local a, d = {}, {}
    for _, v in pairs(by[st .. "/add"] or {}) do a[#a + 1] = v end
    for _, v in pairs(by[st .. "/del"] or {}) do d[#d + 1] = v end
    local ma, md = 0, 0
    for _, v in ipairs(a) do ma = math.max(ma, v) end
    for _, v in ipairs(d) do md = math.max(md, v) end
    lines[#lines + 1] = string.format("%-20s %8.1f %8.1f      %8.1f %8.1f", st, median(a), ma, median(d), md)
  end
  for _, l in ipairs(lines) do log2(l) end
  local out = {"frame,dt_ms,stage,op,n,age"}
  for _, r in ipairs(B.rows) do out[#out + 1] = string.format("%d,%.2f,%s,%s,%s,%s", r.frame, r.dt, r.stage or "",
    r.op or "", r.n or "", r.age or "") end
  local path = "/streambench/bisect_" .. os.date("%Y%m%d_%H%M%S") .. ".csv"
  writeFile(path, table.concat(out, "\n") .. "\n# " .. table.concat(lines, "\n# ") .. "\n")
  log2("written " .. path .. " -- load the level again now: roads, covers, lights were removed for the test")
  pcall(function() B.group:delete() end)
  M.lastBisect = lines
  B = nil
end

function bisectUpdate()
  local now = clock()
  local dt = B.last and now - B.last or 0
  B.last = now
  B.frame = B.frame + 1
  if B.frame > 1 then
    local c = B.cur
    B.rows[#B.rows + 1] = {frame = B.frame, dt = dt, stage = c and c.stage, op = c and c.op, n = c and c.n,
                           age = c and B.age < AFTER and B.age or nil}
  end
  B.age = B.age + 1
  if B.wait > 0 then B.wait = B.wait - 1 return end
  local stageName = B.stage == 0 and "base" or CUTS[B.stage][1]
  local e = B.list[B.i]
  if not e then                                         -- next stage: take the next system out
    B.stage, B.i = B.stage + 1, 1
    local cut = CUTS[B.stage]
    if not cut then return bisectFinish() end
    local ok, err = pcall(cut[2])
    log2("bisect: removed " .. cut[1] .. (ok and "" or (" (failed: " .. tostring(err) .. ")")))
    B.cur, B.wait = nil, 60
    return
  end
  R = {group = B.group}                                  -- dup() puts its object in R.group
  if B.op == 0 then
    pcall(dup, e)
    B.cur, B.op = {stage = stageName, op = "add", n = B.i}, 1
  else
    pcall(function() local o = scenetree.findObjectById(e.dup or -1) if o then o:delete() end end)
    B.cur, B.op, B.i = {stage = stageName, op = "del", n = B.i}, 0, B.i + 1
  end
  R = nil
  B.age, B.wait = 0, AFTER + GAP
  B.last = clock()
end


-- ------------------------------------------------------------------ fps: the three ways of loading over many shapes
-- magliaso_streambench.fps(40): 40 near shapes round the camera, one a frame, made
--   static  dynamic = false (as v3.5 does)
--   dyn     dynamic = true (and left so)
--   swap    dynamic = true, SWAP frames later a static object of the same shape and the dynamic one deleted
-- before each, and after all are in, frames are recorded: the build (what loading costs), then HOLD frames with all
-- of them standing (what drawing them costs: dynamic objects are drawn in every shadow cascade). Then all deleted.
-- Writes /streambench/fps_<time>.csv and a summary per phase: frames, mean, median, p99, max, frames over 50 ms.
local SWAP, HOLD, REST = 3, 300, 90
local MODES = {"static", "dyn", "swap"}

function M.fps(n)
  if R or B or F then log2("already running") return end
  n = tonumber(n) or 40
  local wasOn = extensions.magliaso_stream and extensions.magliaso_stream.status().on
  if extensions.magliaso_stream then extensions.magliaso_stream.setEnabled(false) end
  local g = createObject("SimGroup")
  g.canSave = false
  g:registerObject("mgs_bench")
  scenetree.MissionGroup:addObject(g)
  local list = pick(n)
  F = {list = list, group = g, wasOn = wasOn, mode = 0, phase = "settle", wait = SETTLE, rows = {}, last = nil, frame = 0}
  R = {group = g}                       -- make() adds to R.group
  log2(string.format("fps: %d shapes, modes static, dyn, swap", #list))
end

local function fpsNext()
  F.mode = F.mode + 1
  local m = MODES[F.mode]
  if not m then return false end
  F.phase, F.pos, F.swaps, F.made = "build_" .. m, 1, {}, {}
  return true
end

local function fpsFinish()
  local by, order = {}, {}
  for _, r in ipairs(F.rows) do
    if not by[r.phase] then by[r.phase] = {} order[#order + 1] = r.phase end
    local t = by[r.phase]
    t[#t + 1] = r.dt
  end
  local lines = {"phase           frames   mean    med    p99    max  over50"}
  for _, ph in ipairs(order) do
    local t = by[ph]
    local c, sum, o50 = {}, 0, 0
    for i, v in ipairs(t) do c[i] = v sum = sum + v if v > 50 then o50 = o50 + 1 end end
    table.sort(c)
    lines[#lines + 1] = string.format("%-15s %6d %6.1f %6.1f %6.1f %6.1f %7d", ph, #c, sum / math.max(#c, 1),
      c[math.floor((#c + 1) / 2)] or 0, c[math.max(1, math.floor(#c * 0.99))] or 0, c[#c] or 0, o50)
  end
  for _, l in ipairs(lines) do log2(l) end
  local out = {"frame,dt_ms,phase"}
  for _, r in ipairs(F.rows) do out[#out + 1] = string.format("%d,%.2f,%s", r.frame, r.dt, r.phase) end
  local path = "/streambench/fps_" .. os.date("%Y%m%d_%H%M%S") .. ".csv"
  writeFile(path, table.concat(out, "\n") .. "\n# " .. table.concat(lines, "\n# ") .. "\n")
  log2("written " .. path)
  pcall(function() F.group:delete() end)
  local on = F.wasOn
  M.lastFps = lines
  F, R = nil, nil
  if on and extensions.magliaso_stream then extensions.magliaso_stream.setEnabled(true) end
end

local function delIds(ids) for _, o in ipairs(objs(ids)) do o:delete() end end

function fpsUpdate()
  local now = clock()
  local dt = F.last and now - F.last or 0
  F.last = now
  F.frame = F.frame + 1
  if F.frame > 1 and F.phase ~= "settle" and F.phase ~= "rest" then
    F.rows[#F.rows + 1] = {frame = F.frame, dt = dt, phase = F.phase}
  end
  if F.wait > 0 then F.wait = F.wait - 1 return end
  if F.phase == "settle" then F.phase, F.wait = "none", HOLD return end
  if F.phase == "none" or F.phase == "rest" then
    if not fpsNext() then return fpsFinish() end
    return
  end
  local m = MODES[F.mode]
  if F.phase == "build_" .. m then
    -- swaps due this frame
    for i = #F.swaps, 1, -1 do
      local w = F.swaps[i]
      if F.frame >= w.at then
        local ids = {}
        for _, s in ipairs(w.e.s) do ids[#ids + 1] = make(w.e, s, false) end
        delIds(w.dyn)
        F.made[#F.made + 1] = ids
        table.remove(F.swaps, i)
      end
    end
    local e = F.list[F.pos]
    if e then
      local ids = {}
      local ok, err = pcall(function()
        for _, s in ipairs(e.s) do ids[#ids + 1] = make(e, s, false, m ~= "static" and "dyn" or nil) end
      end)
      if not ok then log("W", TAG, "fps make failed: " .. tostring(err)) end
      if m == "swap" then F.swaps[#F.swaps + 1] = {e = e, dyn = ids, at = F.frame + SWAP}
      else F.made[#F.made + 1] = ids end
      F.pos = F.pos + 1
    elseif #F.swaps == 0 then
      F.phase, F.wait = "hold_" .. m, HOLD
    end
    return
  end
  if F.phase == "hold_" .. m then
    for _, ids in ipairs(F.made) do delIds(ids) end
    F.made = {}
    F.phase, F.wait = "rest", REST
  end
end

function M.summary() return M.last and M.last.summaryLines or "no run yet" end
function M.running() return R ~= nil end

M.onUpdate = onUpdate
M.onClientEndMission = function() if R then pcall(function() R.group:delete() end) R = nil end end
return M
