-- MagliasinaNG: the detailed shapes of the map, in the scene only around the camera and the player's car.
-- Part of the mod; loaded by scripts/magliaso_stream/modScript.lua, active only on magliaso_pura and only when the
-- level has stream/index.json (written by beamng/pipeline/perf_stream.py, which cuts the shapes in two layers).
--
-- What is always there: terrain, Forest, roads of the AI, ALL collision, and a FAR copy (coarsest level) of every
-- split shape, a normal TSStatic of the level. What comes and goes: the NEAR object, the full shape, within "r" metres
-- of its centre (300 m before its coarsest level takes over); it goes beyond "u". Nothing that comes or goes collides,
-- so be:reloadCollision is never called.
-- The far copy is hidden only HIDE_FRAMES after its near object exists, and shown HIDE_FRAMES before the near one is
-- deleted: two layers for a moment, never a hole. If this file does not run, or fails, every far copy is shown (stop()
-- puts them back) and the collision is untouched; shapes of one level (no far copy) are missing then.
--
-- The way objects are made and deleted (createObject, setField, registerObject, setPosRot with the conjugate
-- quaternion, setHidden, dynamic = false, bursts with a share for deletions) and the frame gate follow the streamer of
-- the Ticino map (branch ticino, objects.lua, stream.lua, pace.lua), which took parts from BeamNG.Earth, (c) 2026
-- TecnaGamer, MIT licence (github.com/TecnaGamer/BeamNG.Earth): farfield.lua, governor.lua.
--
-- Files (levels/magliaso_pura/stream): index.json {"version", "cell", "margin", "tiles": {"i_j": entries}};
-- t_<i>_<j>.json [{"n": name of the far object or null, "s": shape or the list of its pieces (a large file is cut: a
-- frame cannot make half an object; the entry counts only when all are there), "p": position, "m": rotationMatrix, "k": scale,
-- "c": centre in the world, "r": load distance, "u": unload distance, "f": other fields}].
--
-- In a time trial of the map (races.json, written by perf_race.py) only the shapes along its road get their near
-- object; the rest of the map stays on its far copies until the trial ends, is left, or the car is OFF_M m off the
-- road of the race. Shapes without a far copy stay as they always are: they would be missing.
--
-- Console:
--   magliaso_stream.setRaceMode(false)   time trials with the whole map in detail, as free driving
--   dump(magliaso_stream.status())       what is loaded, what waits, the slowest object
--   magliaso_stream.setEnabled(false)    every far copy back, every near object deleted
--   magliaso_stream.setEnabled(true)     on again
--   magliaso_stream.setViewScale(1.5)    all distances longer (1 to 8; more memory); without a number: by the game's
--                                        settings again, as at the start: lines of the screen / 1440 times the detail
--                                        factor of Mesh Quality (High 1.5, Ultra 2), from 1 to 3
local M = {}

local LEVEL = "magliaso_pura"
local TAG = "magliaso_stream"
local DIR = "/levels/" .. LEVEL .. "/stream/"
local GROUP = "mgs_stream"          -- the SimGroup of the near objects
local VERSION = 1

M.CHECK_MS = 100          -- the camera and the car are looked at this often
M.MOVE_M = 16             -- and the lists made again only when one of them moved this far
M.BURST_MS = 20           -- objects made in one frame; the engine needs about 8 ms an object (Ticino, measured)
M.BURST_EASY_MS = 12      -- the same while nothing is urgent: at most two such objects, 200 km/h needs 3.5 a second
M.BURST_DEL_MS = 4        -- of each burst, for deletions first (behind the new objects they never came on the Ticino)
M.EVERY_MS = 200          -- between bursts while only the margin is being filled
M.EVERY_BUSY_MS = 100     -- while it is urgent: something is missing inside its own distance, or will be in URGENT_M
M.URGENT_M = 150          -- metres, or more than BUSY objects wait
M.BUSY = 40
M.EVERY_LATE_MS = 40      -- while more than LATE are missing inside their own distance (slow objects at high speed)
M.LATE = 5
M.READ_MS = 3             -- tile files read in a frame
M.HIDE_FRAMES = 2
-- true: the far copy is hidden in the frame the near object is made, and shown in the frame it is deleted. Every change
-- of the scene costs the engine a frame of its own (v3.5 test, 2026-12-22: about 200 ms, nearly the same for one object
-- or for 300), so the two layers swap in one frame instead of two or four.
M.ATOMIC = true
-- true: a near object is made dynamic first and SWAP_FRAMES later replaced by a static one of the same shape. The
-- engine loads a shape for a new static TSStatic in about 200 ms, for a dynamic one in about 27 ms, and a static one of a
-- shape already in memory costs about 9 ms (v3.5 bench, 2026-12-22). Dynamic objects are drawn in every shadow cascade
-- (the Ticino lag of 2026-10-30), so they are kept only for those few frames. SWAP_N: swaps a frame at most.
M.DYN_SWAP = false
M.SWAP_FRAMES = 3
M.SWAP_N = 4
-- true: every near object stays dynamic. Measured (2026-12-22, Magliaso): a static one costs ~200 ms at its first load,
-- a dynamic one ~9-27 ms, and 40 dynamic shapes drew as fast as static ones standing still; on the Ticino dynamic objects
-- were drawn in every shadow cascade (14 vs 83 fps in Lugano), so it is measured while driving before it is the default.
M.DYN_ALL = false
-- dynamic objects whose load distance "r" is at most this many metres cast no shadow (0: all cast). "r" is the distance of
-- the shape's near level + 300 m, so small pieces (benches, signs, small houses) have the shortest.
M.NOSHADOW_R = 0
M.SHOW_MS = 50            -- the far copies of the next deletions are shown this long before the burst that may do them
M.SHOW_N = 8              -- and only of so many: the others keep their near object alone until their turn
M.JUMP_M = 300            -- the car farther than this from where it was CHECK_MS ago: a spawn or a teleport
M.JUMP_MS = 100           -- objects made a frame while the game is paused for it
M.JUMP_MAX_MS = 5000      -- the pause ends at the latest after this
M.JUMP_NEAR_M = 800       -- it waits only for what is missing this near
M.RUSH_MS = 60            -- objects made a burst when only the camera jumped (no pause), until nothing is missing
M.RETRY_MS = 5000         -- an object that could not be made is tried again after this, TRIES times in all
M.TRIES = 3
M.OFF_M = 150             -- m from the race line where the whole map gets its detail again (BACK_M: and loses it again)
M.BACK_M = 100
M.NIGHT_MS = 1000         -- the instance colour (windows lit at night) of a far copy, and the game's settings, are
                          -- looked at this often
-- the frame gate: a frame that changes the scene only after QUIET frames that did not, all of them calm (a lone slow
-- frame is dropped by the engine's own frame time filter, two in a row are not); after GATE_FRAMES it opens anyway
M.QUIET = 2
M.GATE_FRAMES = 8

local floor, max, min, sqrt, huge = math.floor, math.max, math.min, math.sqrt, math.huge
local type, pairs, ipairs, pcall, tostring = type, pairs, ipairs, pcall, tostring

local S = nil             -- everything of the running level; nil: off
local enabled = true
local why = "no level"    -- why it is off
local raceMode = true     -- setRaceMode's
local viewScale = 1
local ownScale = nil      -- setViewScale's

-- fields the loader sets by itself, or that must not be copied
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

-- a warning at most 10 times a kind and level
local function warn(kind, msg)
  local n = (S and S.warned[kind] or 0) + 1
  if S then S.warned[kind] = n end
  if n <= 10 then log("W", TAG, msg .. (n == 10 and " (no more of these are logged)" or "")) end
end

-- The game changes detail level at a size in pixels times $pref::TS::detailAdjust (its Mesh Quality); the files'
-- distances are right for 1440 lines and Normal. More lines or a higher quality: longer. What cannot be read counts 1.
local QUALITY = {High = 1.5, Ultra = 2}
local function screenScale()
  local set, reg = rawget(_G, "settings"), rawget(_G, "VariableRegistry")
  local ok, v = pcall(function() return set.getValue("GraphicDisplayResolutions") end)
  local h = ok and type(v) == "string" and tonumber(v:match("^%s*%d+%D+(%d+)")) or nil
  local okq, q = pcall(function() return reg.get("$pref::TS::detailAdjust") end)
  q = okq and tonumber(q) or nil
  if not q then
    local okn, name = pcall(function() return set.getValue("GraphicMeshQuality") end)
    q = okn and QUALITY[name] or nil
  end
  return max(1, min(max(1, (h or 1440) / 1440) * max(1, q or 1), 3)), h, q
end

local function readScale()
  local k, h, q = screenScale()
  k = ownScale or k
  if S and (h ~= S.lines or q ~= S.quality) then
    S.lines, S.quality = h, q
    log("I", TAG, string.format("%s lines, mesh detail %s: distances x %.2f", tostring(h or "unknown"),
        tostring(q or "unknown"), k))
  end
  if k ~= viewScale then
    viewScale = k
    if S then S.dirty = true end
  end
end

-- ------------------------------------------------------------------ the engine's objects
local function byId(id) return id and scenetree.findObjectById(id) or nil end

local function fieldStr(v)
  local t = type(v)
  if t == "table" then
    local parts = {}
    for i, x in ipairs(v) do parts[i] = tostring(x) end
    return table.concat(parts, " ")
  elseif t == "boolean" then
    return v and "1" or "0"
  end
  return tostring(v)
end

-- setPosRot's quaternion of a level rotationMatrix (its rows are the object's axes): the conjugate of the rotation's
local function quatOf(m)
  local r00, r01, r02, r10, r11, r12, r20, r21, r22 = m[1], m[4], m[7], m[2], m[5], m[8], m[3], m[6], m[9]
  local t, x, y, z, w, s = r00 + r11 + r22
  if t > 0 then
    s = sqrt(t + 1) * 2
    w, x, y, z = 0.25 * s, (r21 - r12) / s, (r02 - r20) / s, (r10 - r01) / s
  elseif r00 > r11 and r00 > r22 then
    s = sqrt(1 + r00 - r11 - r22) * 2
    w, x, y, z = (r21 - r12) / s, 0.25 * s, (r01 + r10) / s, (r02 + r20) / s
  elseif r11 > r22 then
    s = sqrt(1 + r11 - r00 - r22) * 2
    w, x, y, z = (r02 - r20) / s, (r01 + r10) / s, 0.25 * s, (r12 + r21) / s
  else
    s = sqrt(1 + r22 - r00 - r11) * 2
    w, x, y, z = (r10 - r01) / s, (r02 + r20) / s, (r12 + r21) / s, 0.25 * s
  end
  local n = sqrt(x * x + y * y + z * z + w * w)
  return -x / n, -y / n, -z / n, w / n
end
M._quatOf = quatOf

-- the far copy of an entry, or nil (its id is kept; a wrong name is looked for once)
local function farOf(e)
  if not e.n or e.noFar then return nil end
  local o = byId(e.farId)
  if not o then
    o = scenetree.findObject(e.n)
    if o then
      e.farId = o:getID()
    else
      e.noFar = true
      S.noFar = S.noFar + 1
      warn("far", "no far copy " .. e.n .. " in the level")
    end
  end
  return o
end

local function showFar(e)
  if not e.hid then return end
  local o = byId(e.farId)
  if o then o:setHidden(false) end
  e.hid = nil
  S.hidden = S.hidden - 1
end

-- the group again when somebody deleted it (the editor)
local function group()
  local g = byId(S.groupId)
  if g then return g end
  g = createObject("SimGroup")
  if not g then return nil end
  g.canSave = false
  g:registerObject(GROUP)
  scenetree.MissionGroup:addObject(g)
  S.groupId = g:getID()
  return g
end

-- the colour the game gave the far copy (core_environment lights the windows of the objects with nightEmissive that
-- were there when the level started: not the near ones)
local function farColour(e)
  if not (e.f and e.f.nightEmissive) then return nil end
  local far = farOf(e)
  local c = far and far:getField("instanceColor", 0)
  return type(c) == "string" and c ~= "" and c or nil
end

-- one object: a shape, or a piece of one
local function make(e, shape, colour, dyn)
  if FS and FS.fileExists and not FS:fileExists(shape) then error("no such file") end
  local g = group()
  local o = createObject("TSStatic")
  if not (o and g) then error("createObject gave nothing") end
  local ok, err = pcall(function()
    o:setField("shapeName", 0, shape)
    if e.f then
      for k, v in pairs(e.f) do
        if not SKIP[k] then o:setField(k, 0, fieldStr(v)) end
      end
    end
    if colour then o:setField("instanceColor", 0, colour) end
    o:setField("collisionType", 0, "None")
    o:setField("dynamic", 0, dyn and "true" or "false")
    if dyn and M.NOSHADOW_R > 0 and (e.r or 0) <= M.NOSHADOW_R then o:setField("castShadows", 0, "false") end
    o.canSave = false
    local p = e.p
    o:setPosition(vec3(p[1], p[2], p[3]))
    o:registerObject("")
    if e.m then o:setPosRot(p[1], p[2], p[3], quatOf(e.m)) end
    if e.k then o:setScale(vec3(e.k[1], e.k[2], e.k[3])) end
    g:addObject(o)
    if colour and o.updateInstanceRenderData then o:updateInstanceRenderData() end
  end)
  if not ok then
    pcall(function() o:delete() end)
    error(err, 0)
  end
  return o
end

-- the near objects of an entry out of the scene; the number of calls that failed
local function drop(e)
  local bad = 0
  for i = #e.ids, 1, -1 do
    local id = e.ids[i]
    e.ids[i] = nil
    if not pcall(function() local o = byId(id) if o then o:delete() end end) then bad = bad + 1 end
  end
  return bad
end

-- ------------------------------------------------------------------ the lists
-- An entry has "ids", its objects in the scene; "id" (the last one's) only when all its pieces are there.
-- Make the next object of e; true when the scene changed.
local function add(e)
  if e.id or not e.want then return false end
  local s, t0 = S, clock()
  local shape = e.s[#e.ids + 1]
  local okc, colour = pcall(farColour, e)
  colour = okc and colour or nil
  if #e.ids > 0 then colour = e.night end                   -- all pieces alike; nightSync() changes them together
  local dyn = M.DYN_SWAP or M.DYN_ALL
  local ok, o = pcall(make, e, shape, colour, dyn)
  if S ~= s then                        -- the level ended inside the engine's call
    if ok then pcall(function() o:delete() end) end
    return true
  end
  local ms = clock() - t0
  S.madeMs = S.madeMs + ms
  if ms > S.slowMs then S.slowMs, S.slowShape = ms, shape end
  if ms > 30 then S.slow30 = S.slow30 + 1 end
  if not ok then
    e.fails = (e.fails or 0) + 1
    e.retryAt = e.fails < M.TRIES and clock() + M.RETRY_MS or huge
    if e.retryAt < huge then S.retryAt = min(S.retryAt, e.retryAt) end
    S.failed = S.failed + 1
    warn("make", "object not made (try " .. e.fails .. "): " .. tostring(shape) .. ": " .. tostring(o))
    if #e.ids == 0 then return false end
    S.live = S.live - #e.ids                                -- not half a shape for good
    e.t.live = e.t.live - 1
    drop(e)
    return true
  end
  e.ids[#e.ids + 1] = o:getID()
  if M.DYN_SWAP then S.swaps[#S.swaps + 1] = {e = e, k = #e.ids, id = e.ids[#e.ids], at = S.frame + M.SWAP_FRAMES} end
  S.live, S.made = S.live + 1, S.made + 1
  if #e.ids == 1 then e.t.live, e.night = e.t.live + 1, colour end
  if colour and not S.nightOf then S.nightOf, S.night = e, colour end
  if #e.ids < #e.s then return true end
  e.id, e.frame, e.out, e.fails = e.ids[#e.ids], S.frame, nil, nil
  if e.n then
    if M.ATOMIC then
      local far = farOf(e)
      if far and not e.hid then
        far:setHidden(true)
        e.hid = true
        S.hidden = S.hidden + 1
      end
    else
      S.toHide[#S.toHide + 1] = e
    end
  end
  return true
end

-- The next n deletions: their far copies are shown now, HIDE_FRAMES before the near objects may go.
local function showNext(n)
  for i = S.dpos, min(#S.dels, S.dpos + n - 1) do
    local e = S.dels[i]
    if e.ids[1] and not e.want and not e.out then
      e.out = S.frame
      showFar(e)
    end
  end
end

-- the far copy of the first deletion is shown, but not yet long enough
local function tooEarly()
  if M.ATOMIC then return false end
  local e = S.dels[S.dpos]
  return e and e.ids[1] and not e.want and not (e.out and S.frame - e.out >= M.HIDE_FRAMES)
end

local function del(e)
  local n = #e.ids
  if n == 0 or e.want then return false end
  if M.ATOMIC then showFar(e) end
  e.id, e.out = nil, nil
  e.t.live = e.t.live - 1
  S.live, S.deleted = S.live - n, S.deleted + n
  if drop(e) > 0 then warn("delete", "a near object of " .. e.s[1] .. " was not deleted") end
  return true
end

-- One burst: deletions for BURST_DEL_MS, new objects for the rest, deletions again when time is left.
local function burst(ms)
  local s, t0, n = S, clock(), 0
  local function dels(lim)
    while S == s and s.dpos <= #s.dels and not tooEarly() and clock() - t0 < lim do
      if del(s.dels[s.dpos]) then n = n + 1 end
      s.dpos = s.dpos + 1
    end
  end
  dels(min(M.BURST_DEL_MS, ms))
  while S == s and s.apos <= #s.adds and clock() - t0 < ms do
    local e = s.adds[s.apos]
    if add(e) then n = n + 1 end
    if S ~= s then return n end
    if e.id or #e.ids == 0 or not e.want then               -- whole, failed or not wanted any more: the next
      s.apos = s.apos + 1
      if e.key < 0 then s.missing = s.missing - 1 end
    end
  end
  dels(ms)
  return n
end

-- all pieces still there (somebody may delete one in the editor)
local function whole(e)
  for _, id in ipairs(e.ids) do
    if not byId(id) then return false end
  end
  return true
end

-- The dynamic objects of DYN_SWAP replaced by static ones (oldest first, SWAP_N a frame). An object deleted meanwhile
-- (its entry dropped) is skipped; a static one that cannot be made leaves the dynamic one where it is.
local function swaps()
  local q, n, keep = S.swaps, 0, 0
  for i = 1, #q do
    local w = q[i]
    q[i] = nil
    local e = w.e
    if e.ids[w.k] ~= w.id then                              -- gone already
    elseif S.frame < w.at or n >= M.SWAP_N then
      keep = keep + 1
      q[keep] = w
    else
      n = n + 1
      local s = S
      local ok, o = pcall(make, e, e.s[w.k], e.night, false)
      if S ~= s then
        if ok then pcall(function() o:delete() end) end
        return
      end
      if ok then
        local nid = o:getID()
        e.ids[w.k] = nid
        if e.id == w.id then e.id = nid end
        S.swapped = S.swapped + 1
        if not pcall(function() local d = byId(w.id) if d then d:delete() end end) then
          warn("swap", "a dynamic object of " .. tostring(e.s[w.k]) .. " was not deleted")
        end
      else
        S.swapFailed = S.swapFailed + 1
        warn("swap", "static object not made, the dynamic one stays: " .. tostring(e.s[w.k]) .. ": " .. tostring(o))
      end
    end
  end
end

local function hideFars()
  local q, keep = S.toHide, 0
  for i = 1, #q do
    local e = q[i]
    q[i] = nil
    if e.id and not e.out and not e.hid then
      if S.frame - e.frame < M.HIDE_FRAMES then
        keep = keep + 1
        q[keep] = e
      elseif whole(e) then
        local o = farOf(e)
        if o then
          o:setHidden(true)
          e.hid = true
          S.hidden = S.hidden + 1
        end
      else                              -- somebody else deleted the near object: make it again
        S.live, S.dirty = S.live - #e.ids, true
        e.id = nil
        e.t.live = e.t.live - 1
        drop(e)
      end
    end
  end
end

local byKey = function(a, b) return a.key < b.key end
local byOut = function(a, b) return a.out < b.out end

-- ------------------------------------------------------------------ the time trials
local function readRaces()
  local ok, d = pcall(jsonReadFile, DIR .. "races.json")
  S.races = ok and type(d) == "table" and d.version == VERSION and type(d.races) == "table" and d.races or {}
end

local function raceId()
  local mm = rawget(_G, "gameplay_missions_missionManager")
  if not (raceMode and mm and mm.getForegroundMissionId) then return nil end
  local ok, id = pcall(mm.getForegroundMissionId)
  return ok and type(id) == "string" and id or nil
end

-- The names of the shapes along the road of the time trial being driven in S.along; nil: the whole map. From the moment
-- the mission is chosen (its start screen), so the road is ready when the race starts.
local function lookRace()
  local id = raceId()
  if id ~= S.raceId then
    S.raceId, S.race = id, nil
    local q = id and S.races[id]
    if type(q) == "table" and type(q.near) == "table" and type(q.line) == "table" and #q.line > 0 then
      local names = {}
      for _, n in ipairs(q.near) do names[n] = true end
      S.race = {line = q.line, names = names}
      log("I", TAG, "time trial " .. id .. ": detail along its road only")
    end
  end
  local along, c = nil, S.car
  if S.race and c then
    local d2 = huge
    for _, p in ipairs(S.race.line) do d2 = min(d2, (p[1] - c[1]) ^ 2 + (p[2] - c[2]) ^ 2) end
    local lim = S.along and M.OFF_M or M.BACK_M
    if d2 <= lim * lim then along = S.race.names end
  end
  if along ~= S.along then S.along, S.dirty = along, true end
end

-- What should be in the scene for the places S.at (1 or 2 of x, y, z): the lists of what to make and to delete.
-- First what is missing inside its own distance (key < 0), nearest first; then the margin, by the metres left before
-- the shape is needed.
local function retarget()
  local at, adds, dels, late, missing = S.at, {}, {}, {}, 0
  local x1, y1, z1, x2, y2, z2 = at[1], at[2], at[3], at[4], at[5], at[6]
  local cell, margin, now, along = S.cell, S.margin, clock(), S.along
  S.retryAt = huge
  for _, t in ipairs(S.tiles) do
    local gap = huge
    for i = 1, #at, 3 do
      local dx = max(t.x - at[i], 0, at[i] - t.x - cell)
      local dy = max(t.y - at[i + 1], 0, at[i + 1] - t.y - cell)
      gap = min(gap, dx * dx + dy * dy)
    end
    local reach = t.reach + (viewScale - 1) * max(t.reach - margin, 0)
    if t.live > 0 or gap <= reach * reach then
      for _, e in ipairs(t.list) do
        local c = e.c
        local d2 = (c[1] - x1) ^ 2 + (c[2] - y1) ^ 2 + (c[3] - z1) ^ 2
        if x2 then d2 = min(d2, (c[1] - x2) ^ 2 + (c[2] - y2) ^ 2 + (c[3] - z2) ^ 2) end
        local d = along and e.n and not along[e.n] and huge or sqrt(d2)
        local need = max(e.r - margin, 0) * viewScale        -- where the far copy is as good
        if e.ids[1] then
          if d > need + margin + (e.u - e.r) then
            e.want = false
            local q = e.out and dels or late
            q[#q + 1] = e
          else
            e.want = true
            if e.out then                                   -- back in range before it was deleted
              e.out = nil
              if e.n and e.id then S.toHide[#S.toHide + 1] = e end
            end
          end
        end
        if e.id or e.ids[1] and not e.want then             -- nothing to make
        elseif e.want and e.ids[1] or d <= need + margin then
          e.want = true
          if not e.retryAt or now >= e.retryAt then
            e.key = d < need and d - 1e6 or d - need
            if e.key < 0 then missing = missing + 1 end
            adds[#adds + 1] = e
          elseif e.retryAt < S.retryAt then
            S.retryAt = e.retryAt
          end
        else
          e.want = false
        end
      end
    end
  end
  table.sort(adds, byKey)
  table.sort(dels, byOut)                                   -- far copy shown already: these first, the oldest first
  for _, e in ipairs(late) do dels[#dels + 1] = e end
  S.adds, S.apos, S.dels, S.dpos, S.missing = adds, 1, dels, 1, missing
  S.dirty = false
  S.retargets = S.retargets + 1
end

-- ------------------------------------------------------------------ the tile files
local function num3(t) return type(t) == "table" and type(t[1]) == "number" and type(t[2]) == "number"
  and type(t[3]) == "number" end

local function readTile(q)
  local ok, list = pcall(jsonReadFile, DIR .. "t_" .. q.key .. ".json")
  if not ok or type(list) ~= "table" then
    S.badTiles = S.badTiles + 1
    warn("tile", "tile file t_" .. q.key .. ".json cannot be read: its far copies stay")
    return
  end
  local t = {x = q.x, y = q.y, list = {}, reach = 0, live = 0}
  for _, e in ipairs(list) do
    local names = type(e) == "table" and (type(e.s) == "string" and {e.s} or e.s)
    if type(names) == "table" and type(names[1]) == "string" and num3(e.p) and num3(e.c) and type(e.r) == "number"
      and (e.m == nil or type(e.m) == "table" and #e.m == 9) and (e.k == nil or num3(e.k))
      and (e.f == nil or type(e.f) == "table") then
      if type(e.n) ~= "string" then e.n = nil end
      e.u = type(e.u) == "number" and max(e.u, e.r) or e.r + 100
      e.t, e.s, e.ids = t, names, {}
      -- the centre may lie a little outside its tile (a rounded number): the tile's reach takes it in
      t.reach = max(t.reach, e.r + 1)
      t.list[#t.list + 1] = e
      -- after a run that ended without stop(): its far copies are still hidden
      if S.leftover and e.n then
        local o = farOf(e)
        if o then o:setHidden(false) end
      end
    else
      S.badEntries = S.badEntries + 1
      warn("entry", "a broken entry in t_" .. q.key .. ".json")
    end
  end
  S.tiles[#S.tiles + 1] = t
  S.entries = S.entries + #t.list
  S.dirty = true
end

local function readTiles(ms)
  local t0, s = clock(), S
  if not S.readSorted and S.at then                         -- the nearest first
    local x, y, h = S.at[1], S.at[2], S.cell / 2
    for _, q in ipairs(S.toRead) do q.d = (q.x + h - x) ^ 2 + (q.y + h - y) ^ 2 end
    table.sort(S.toRead, function(a, b) return a.d > b.d end)
    S.readSorted = true
  end
  while S == s and #S.toRead > 0 and clock() - t0 < ms do
    readTile(table.remove(S.toRead))
  end
end

-- ------------------------------------------------------------------ the pause of a spawn or a teleport
local function sta() return rawget(_G, "simTimeAuthority") end

local function pauseGame()
  local a = sta()
  if S.paused or not (a and a.pause and a.getPause) then return end
  if a.getPause() then return end                           -- the player's own pause: nothing to do, nothing to undo
  -- as a request: a menu's own one keeps the game paused after ours ended, and BeamMP can ignore both
  if a.pushPauseRequest and a.popPauseRequest then
    S.paused = "request"
    a.pushPauseRequest(TAG)
  else
    S.paused = "plain"
    a.pause(true)
  end
end

local function resumeGame()
  if not (S and S.paused) then return end
  local how = S.paused
  S.paused = nil
  if how == "request" then sta().popPauseRequest(TAG) else sta().pause(false) end
end

-- ------------------------------------------------------------------ on and off
-- Every far copy shown, every near object deleted, the game going on. Each object on its own: one that fails does not
-- keep the others from coming back.
local function stop(reason)
  local s = S
  why = reason or "off"
  if not s then return end
  local bad = 0
  for _, t in ipairs(s.tiles) do
    for _, e in ipairs(t.list) do
      if e.hid and not pcall(showFar, e) then bad = bad + 1 end
    end
  end
  for _, t in ipairs(s.tiles) do
    for _, e in ipairs(t.list) do
      bad = bad + drop(e)
    end
  end
  pcall(resumeGame)
  pcall(function() local g = byId(s.groupId) if g then g:delete() end end)
  S = nil
  log("I", TAG, string.format("stopped (%s): %d objects made, %d deleted while driving%s", why, s.made, s.deleted,
      bad > 0 and (", " .. bad .. " calls failed") or ""))
end

local function start()
  if S then stop("restart") end
  if not enabled then why = "disabled" return end
  local ok, idx = pcall(jsonReadFile, DIR .. "index.json")
  if not ok or type(idx) ~= "table" or type(idx.tiles) ~= "table" then
    why = "no stream/index.json"
    return
  end
  if idx.version ~= VERSION then
    why = "stream/index.json of version " .. tostring(idx.version)
    log("E", TAG, why .. ", this file reads " .. VERSION .. ": the far copies stay")
    return
  end
  S = {cell = tonumber(idx.cell) or 384, margin = tonumber(idx.margin) or 300, tiles = {}, toRead = {}, entries = 0,
       adds = {}, apos = 1, dels = {}, dpos = 1, toHide = {}, missing = 0, retryAt = huge, warned = {},
       swaps = {}, swapped = 0, swapFailed = 0,
       frame = 0, lastWork = -1e9, waited = 0, w1 = huge, w2 = huge, lastBurst = -1e9, lastCheck = -1e9, lastNight = 0,
       live = 0, hidden = 0, made = 0, deleted = 0, failed = 0, noFar = 0, badTiles = 0, badEntries = 0,
       madeMs = 0, slowMs = 0, slow30 = 0, retargets = 0, bursts = 0, jumps = 0}
  why = nil
  readScale()
  for key in pairs(idx.tiles) do
    local i, j = tostring(key):match("^(%-?%d+)_(%-?%d+)$")
    if i then
      S.toRead[#S.toRead + 1] = {key = key, x = tonumber(i) * S.cell, y = tonumber(j) * S.cell}
    end
  end
  readRaces()
  local n = #S.toRead
  local old = scenetree.findObject(GROUP)                   -- left by a run that ended without stop()
  if old then
    S.leftover = true
    readTiles(huge)                                         -- all: the far copies first, then their near objects go
    old:delete()
  end
  log("I", TAG, "on: " .. n .. " tiles")
end

-- ------------------------------------------------------------------ every frame
-- The camera and the car. Returns true when the car is somewhere else at once (a spawn, a teleport, another car).
-- A camera that does it alone sets S.rush.
local function look()
  local at, jumped = {}, false
  local veh = getPlayerVehicle and getPlayerVehicle(0)
  local p = veh and veh:getPosition()
  if p then
    local c = S.car
    jumped = not c or (p.x - c[1]) ^ 2 + (p.y - c[2]) ^ 2 + (p.z - c[3]) ^ 2 > M.JUMP_M * M.JUMP_M
    S.car = {p.x, p.y, p.z}
    at[1], at[2], at[3] = p.x, p.y, p.z
  else
    S.car = nil
  end
  local cam = rawget(_G, "core_camera")
  if cam and cam.getPositionXYZ then
    local ok, x, y, z = pcall(cam.getPositionXYZ)
    if ok and type(x) == "number" and type(y) == "number" and x == x and y == y then
      z = type(z) == "number" and z or 0
      local c = S.cam
      local far = c and (x - c[1]) ^ 2 + (y - c[2]) ^ 2 + (z - c[3]) ^ 2 > M.JUMP_M * M.JUMP_M
      S.cam = {x, y, z}
      -- beside the car it adds nothing
      if not at[1] or (x - at[1]) ^ 2 + (y - at[2]) ^ 2 + (z - at[3]) ^ 2 > 50 * 50 then
        at[#at + 1], at[#at + 2], at[#at + 3] = x, y, z
        if far then S.rush = true end
      end
    end
  end
  if not at[1] then return false end                        -- nothing to follow: what is there stays
  local old, moved = S.at, true
  if old and #old == #at then
    moved = false
    for i = 1, #at, 3 do
      if (at[i] - old[i]) ^ 2 + (at[i + 1] - old[i + 1]) ^ 2 + (at[i + 2] - old[i + 2]) ^ 2 > M.MOVE_M * M.MOVE_M then
        moved = true
      end
    end
  end
  if moved then S.at, S.dirty = at, true end
  return jumped
end

local function gateOpen(paused)
  if S.frame - S.lastWork <= M.QUIET then return false end
  if paused then return true end
  local calm = S.base and max(S.w1, S.w2) <= S.base + max(2, 0.25 * S.base)
  if calm or S.waited >= M.GATE_FRAMES then
    S.waited = 0
    return true
  end
  S.waited = S.waited + 1
  return false
end

local function work(ms)
  local s = S
  if burst(ms) > 0 and S == s then
    S.lastWork, S.bursts = S.frame, S.bursts + 1
  end
  if S == s then S.lastBurst = clock() end
end

local function jumpFrame(now)
  local j = S.jump
  readTiles(M.JUMP_MS)
  if S.dirty then retarget() end
  local near = false
  -- (the list is sorted: the nearest missing one is the next)
  if #S.toRead > 0 then
    near = true
  elseif S.apos <= #S.adds and S.adds[S.apos].key < M.JUMP_NEAR_M - 1e6 then
    near = true
  end
  if not M.ATOMIC then showNext(huge) end
  if near and now - j.t0 < M.JUMP_MAX_MS then
    j.settle = M.HIDE_FRAMES + 1
    pauseGame()
    local a = sta()
    if S.paused and not a.getPause() then                   -- somebody lets the game run (or it may not be paused):
      resumeGame()                                          -- the car drives, so the usual pace
      S.jump = nil
      return
    end
    work(M.JUMP_MS)
    return
  end
  j.settle = (j.settle or 0) - 1                            -- the far copies are hidden before the game goes on
  if j.settle <= 0 then
    S.jump = nil
    resumeGame()
  end
end

-- Only here S.night changes: an object made after the dusk has its colour already, the others get it now.
local function nightSync()
  local e = S.nightOf
  if not e then return end
  local c = farColour(e)
  if not c or c == S.night then return end
  S.night = c
  for _, t in ipairs(S.tiles) do
    if t.live > 0 then
      for _, x in ipairs(t.list) do
        local k = x.ids[1] and farColour(x)
        if k and k ~= x.night then
          x.night = k
          for _, id in ipairs(x.ids) do
            local o = byId(id)
            if o then
              o:setField("instanceColor", 0, k)
              if o.updateInstanceRenderData then o:updateInstanceRenderData() end
            end
          end
        end
      end
    end
  end
end

local function update()
  local now = clock()
  S.frame = S.frame + 1
  if S.lastNow then
    S.w2, S.w1 = S.w1, now - S.lastNow
    if S.frame - S.lastWork > M.QUIET then                  -- an average of the frames without work
      S.base = S.base and S.base + (min(S.w1, 4 * S.base) - S.base) * 0.05 or S.w1
    end
  end
  S.lastNow = now
  if #S.toHide > 0 then hideFars() end
  if #S.swaps > 0 then swaps() end
  if now - S.lastCheck >= M.CHECK_MS then
    S.lastCheck = now
    local x, y = S.car and S.car[1], S.car and S.car[2]
    if look() then
      S.jump, S.dirty, S.rush = {t0 = now}, true, nil
      S.jumps = S.jumps + 1
      if x then log("I", TAG, string.format("the car went from (%.0f, %.0f) to (%.0f, %.0f)", x, y, S.car[1], S.car[2])) end
    end
    lookRace()
    if now >= S.retryAt then S.dirty = true end
    if now - S.lastNight >= M.NIGHT_MS then
      S.lastNight = now
      nightSync()
      readScale()
    end
  end
  if S.jump then return jumpFrame(now) end
  if #S.toRead > 0 then readTiles(M.READ_MS) end
  if not S.at then return end
  if S.dirty then retarget() end
  local na = #S.adds - S.apos + 1
  if na <= 0 and S.dpos > #S.dels then return end           -- nothing to do: the usual frame
  local a = sta()
  local paused = a and a.getPause and a.getPause() or false
  local urgent = S.missing > 0 or na > M.BUSY or paused or na > 0 and S.adds[S.apos].key < M.URGENT_M
  if S.missing == 0 then S.rush = nil end
  local every = S.rush and 0 or S.missing > M.LATE and M.EVERY_LATE_MS or urgent and M.EVERY_BUSY_MS or M.EVERY_MS
  if now - S.lastBurst < every - M.SHOW_MS then return end
  if not M.ATOMIC then showNext(M.SHOW_N) end
  if now - S.lastBurst < every or tooEarly() or not gateOpen(paused) then return end
  work(S.rush and M.RUSH_MS or urgent and M.BURST_MS or M.BURST_EASY_MS)
end

local function onUpdate()
  if not S then return end
  local ok, err = pcall(update)
  if not ok then
    log("E", TAG, "stopped by an error, the far copies are back: " .. tostring(err))
    pcall(stop, "error: " .. tostring(err))
  end
end

local function onLevel(path)
  if type(path) == "string" and path:find("/" .. LEVEL .. "/", 1, true) then
    local ok, err = pcall(start)
    if not ok then
      log("E", TAG, "not started: " .. tostring(err))
      pcall(stop, "error: " .. tostring(err))
    end
  else
    stop("no level")
  end
end

-- ------------------------------------------------------------------ console
function M.status()
  if not S then return {on = false, why = why} end
  return {on = true, tiles = #S.tiles, tilesToRead = #S.toRead, entries = S.entries, near = S.live,
          farHidden = S.hidden, toMake = max(#S.adds - S.apos + 1, 0), missing = S.missing,
          toDelete = max(#S.dels - S.dpos + 1, 0), made = S.made, deleted = S.deleted, failed = S.failed,
          noFarCopy = S.noFar, badTiles = S.badTiles, badEntries = S.badEntries, bursts = S.bursts, jumps = S.jumps,
          pausedForJump = S.paused or false, msPerObject = S.made > 0 and S.madeMs / S.made or 0,
          race = S.along and S.raceId or nil, slowestMs = S.slowMs, slowestShape = S.slowShape, over30ms = S.slow30, viewScale = viewScale,
          lines = S.lines or "unknown", meshDetail = S.quality or "unknown", following = #(S.at or {}) / 3,
          dynSwap = M.DYN_SWAP, dynAll = M.DYN_ALL, noShadowR = M.NOSHADOW_R, swapped = S.swapped, swapFailed = S.swapFailed, swapsWaiting = #S.swaps}
end

function M.setEnabled(on)
  enabled = on and true or false
  if not enabled then
    stop("disabled")
  elseif not S then
    onLevel(getMissionFilename and getMissionFilename() or nil)
  end
  return M.status()
end

-- For A/B laps: "static", "dyn" (all dynamic) or "dynlow" (all dynamic, no shadows from objects with r <= noShadowR,
-- default 600). Every near object is made again in the new way (a restart: wait until toMake is 0 before measuring).
function M.setMode(mode, noShadowR)
  M.DYN_SWAP = false
  M.DYN_ALL = mode == "dyn" or mode == "dynlow"
  M.NOSHADOW_R = mode == "dynlow" and (tonumber(noShadowR) or 600) or 0
  if S then start() end
  return M.status()
end

function M.setRaceMode(on)
  raceMode = on and true or false
  return M.status()
end

function M.setViewScale(k)
  ownScale = tonumber(k) and max(1, min(tonumber(k), 8)) or nil
  readScale()
  return viewScale
end

-- The World Editor saves the far copies as they are: all shown while it does.
local function beforeSave()
  if not S or S.saving then return end
  S.saving = {}
  for _, t in ipairs(S.tiles) do
    for _, e in ipairs(t.list) do
      local o = e.hid and byId(e.farId)
      if o then
        o:setHidden(false)
        S.saving[#S.saving + 1] = e
      end
    end
  end
end

local function afterSave()
  local list = S and S.saving
  if not list then return end
  S.saving = nil
  for _, e in ipairs(list) do
    local o = e.hid and e.id and byId(e.farId)
    if o then o:setHidden(true) end
  end
end

M.onEditorBeforeSaveLevel, M.onEditorAfterSaveLevel = beforeSave, afterSave
M.onUpdate = onUpdate
M.onClientPostStartMission = onLevel
M.onClientEndMission = function() stop("no level") end
M.onExtensionUnloaded = function() stop("unloaded") end
M.onExtensionLoaded = function()
  if getMissionFilename then onLevel(getMissionFilename()) end
end

return M
