"""The streaming loader (lua/ge/extensions/magliaso/stream.lua) in LuaJIT against a small fake of the game.

    python -m pytest tests/test_stream_lua.py        (needs lupa: pip install lupa; skipped without)

The fake has a clock of its own: a frame takes 1/60 s, an object costs SPAWN_MS (8 ms, measured on the Ticino) and a
deletion DEL_MS (a guess). It raises when a far copy is hidden without its near object in the scene, when a near object
goes less than two frames after its far copy came back (while driving; switching off does both at once), when a
streamed object collides, and when anything asks for be:reloadCollision: the loader logs an error then, and frame()
fails on one. World.check() looks for holes and is called after every frame.
Not shown here: what the real engine does with these calls, its frame times and its memory.
"""
import json
import math
import os
import random

import pytest

lupa = pytest.importorskip("lupa")
try:
    from lupa.luajit21 import LuaRuntime
except ImportError:
    LuaRuntime = pytest.importorskip("lupa.luajit20").LuaRuntime

HERE = os.path.dirname(os.path.abspath(__file__))
BEAMNG = os.path.join(HERE, "..", "..")
LUA = os.path.join(BEAMNG, "mod/lua/ge/extensions/magliaso/stream.lua")
MODSCRIPT = os.path.join(BEAMNG, "mod/scripts/magliaso_stream/modScript.lua")
LEVEL = "/levels/magliaso_pura/main.level.json"
KMH = 1 / 3.6

FAKE = r"""
local py = ...
W = {dynOk = true, ms = 0, frame = 0, objs = {}, names = {}, nextId = 100, made = 0, deleted = 0, spawnMs = 8, delMs = 0.5, showFrames = 2,
     logs = {}, paused = false, toggles = 0, wide = 0, createCalls = 0, reads = 0}
function vec3(x, y, z) return {x = x, y = y, z = z} end
function log(l, tag, msg) W.logs[#W.logs + 1] = l .. " " .. msg end
function hptimer()
  local t0 = W.ms
  return {stopAndReset = function() local d = W.ms - t0; t0 = W.ms; return d end}
end
local Obj = {}
Obj.__index = Obj
local function new(cls)
  local o = setmetatable({id = W.nextId, cls = cls, f = {}, hidden = false}, Obj)
  W.nextId = W.nextId + 1
  return o
end
function Obj:setField(k, i, v)
  assert(i == 0 and type(k) == "string" and type(v) == "string", "setField(" .. tostring(k) .. ")")
  self.f[k] = v
end
function Obj:updateInstanceRenderData() self.drawn = self.f.instanceColor end
function Obj:getField(k) return self.f[k] or "" end
function Obj:setPosition(p) assert(p.x and p.y and p.z); self.pos = p end
function Obj:getPosition() return self.pos end
function Obj:setPosRot(x, y, z, a, b, c, d) assert(self.reg); self.pos = vec3(x, y, z); self.q = {a, b, c, d} end
function Obj:setScale(v) assert(self.reg); self.scale = v end
function Obj:getID() return self.id end
function Obj:registerObject(name)
  if W.registerError then error("engine says no") end
  self.reg, self.born = true, W.frame
  self.drawn = self.f.instanceColor or "1 1 1 1"         -- the engine reads the field here and on updateInstanceRenderData
  W.objs[self.id] = self
  if name ~= "" then self.name = name; W.names[name] = self end
  if self.cls == "TSStatic" and not self.isFar then
    assert(self.f.collisionType == "None" and self.canSave == false)
    assert(self.f.dynamic == "false" or (W.dynOk and self.f.dynamic == "true"))
    W.ms = W.ms + W.spawnMs
    W.made = W.made + 1
    self.near = true
    if W.onRegister then W.onRegister() end
  end
end
function Obj:setHidden(h)
  if h then
    assert(self.isFar, "only far copies are hidden")
    local n = W.nearOf(self)
    assert(n and W.frame - n.born >= (W.atomic and 0 or 2), "far copy hidden without its near object: " .. self.name)
  elseif self.hidden then
    self.shownAt = W.frame
  end
  self.hidden = h
end
function Obj:addObject(o) self.kids = self.kids or {}; self.kids[o.id] = o; o.group = self end
function Obj:delete()
  if not W.objs[self.id] then return end
  if self.near and not (W.dynLate and self.f.dynamic == "true") then  -- a dynamic one goes when its static one is there
    local f = W.farOf[self.f.shapeName]
    assert(not (f and (f.hidden or f.shownAt and W.frame - f.shownAt < (W.atomic and 0 or W.showFrames))), "near object gone too early")
  end
  if self.kids then for _, k in pairs(self.kids) do k:delete() end end
  if self.group then self.group.kids[self.id] = nil end
  W.objs[self.id] = nil
  if self.name then W.names[self.name] = nil end
  if self.near then W.deleted = W.deleted + 1; W.ms = W.ms + W.delMs end
end
W.farBy, W.farOf = {}, {}              -- by the first piece, by every piece
function W.nearOf(far)                   -- the youngest piece, when all are there
  local young, n = nil, 0
  for _, o in pairs(scenetree.g and scenetree.g.kids or {}) do
    if W.farOf[o.f.shapeName] == far then
      n = n + 1
      if not young or o.born > young.born then young = o end
    end
  end
  return n == #far.shapes and young or nil
end
function W.addFar(name, ...)
  local o = new("TSStatic")
  o.isFar, o.shapes = true, {...}
  o.f.instanceColor = "0 0 0 1"
  o:registerObject(name)
  W.farBy[o.shapes[1]] = o
  for _, s in ipairs(o.shapes) do W.farOf[s] = o end
end
-- after every frame: a hidden far copy has its near object
function W.check()
  local near = {}
  local g = scenetree.findObject("mgs_stream")
  for _, o in pairs(g and g.kids or {}) do
    assert(not near[o.f.shapeName], "made twice: " .. o.f.shapeName)
    near[o.f.shapeName] = true
  end
  local h = 0
  for s, f in pairs(W.farBy) do
    if f.hidden then
      h = h + 1
      for _, p in ipairs(f.shapes) do assert(near[p], "hole: " .. f.name) end
    end
  end
  return h
end
function createObject(cls)
  W.createCalls = W.createCalls + 1
  if W.createNil and cls == "TSStatic" then return nil end
  local o = new(cls)
  if cls == "SimGroup" then scenetree.g = o end
  return o
end
scenetree = {findObjectById = function(id) return W.objs[id] end, findObject = function(n) return W.names[n] end}
scenetree.MissionGroup = new("SimGroup")
be = {reloadCollision = function() error("reloadCollision") end}
FS = {fileExists = function(_, p) return not (W.noFile and p == W.noFile) end}
function jsonReadFile(p) W.reads = W.reads + 1; return py.read(p) end
simTimeAuthority = {pause = function(b) W.paused = b; W.toggles = W.toggles + 1 end, getPause = function() return W.paused end}
function getMissionFilename() return W.mission or "" end
function getPlayerVehicle() if W.car then return {getPosition = function() return vec3(W.car[1], W.car[2], W.car[3]) end} end end
core_camera = {getPositionXYZ = function() if W.cam then return W.cam[1], W.cam[2], W.cam[3] end end}
"""


class World:
    """A square town: `step` m between shapes, every third one a one-level shape without a far copy."""

    def __init__(self, x0=-3000, x1=3000, y0=-600, y1=600, step=60, entries=None, broken=()):
        rnd = random.Random(4)
        self.files, self.entries, self.may_fail = {}, [], False
        if entries is None:
            entries = []
            for x in range(x0, x1, step):
                for y in range(y0, y1, step):
                    need = rnd.choice((140, 207, 207, 450, 937))
                    n = len(entries)
                    entries.append({"n": None if n % 3 == 2 else f"mgs_{n}", "s": f"/levels/magliaso_pura/s{n}.cdae",
                                    "p": [x, y, 0], "c": [x + 5.0, y + 5.0, 0.0], "r": need + 300, "u": need + 400,
                                    "f": {"decalType": "None", "useInstanceRenderData": True}})
        tiles = {}
        for e in entries:
            tiles.setdefault((math.floor(e["c"][0] / 384), math.floor(e["c"][1] / 384)), []).append(e)
        d = "/levels/magliaso_pura/stream/"
        for (i, j), v in tiles.items():
            self.files[f"{d}t_{i}_{j}.json"] = json.dumps(v)
        self.files[d + "index.json"] = json.dumps({"version": 1, "cell": 384, "margin": 300,
                                                   "tiles": {f"{i}_{j}": len(v) for (i, j), v in tiles.items()}})
        for k in broken:
            self.files[f"{d}t_{k}.json"] = '[{"n":"mgs'
        self.entries = entries
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(FAKE, self)
        self.W = self.lua.globals().W
        for e in entries:
            if e["n"]:
                self.W.addFar(e["n"], *([e["s"]] if isinstance(e["s"], str) else e["s"]))
        self.load()

    def load(self):
        with open(LUA, encoding="utf-8") as f:
            self.M = self.lua.execute(f.read())
        self.W.atomic = bool(self.M.ATOMIC)         # the two layers swap in one frame (2026-12-22)
        self.M.onExtensionLoaded()

    def read(self, path):                            # jsonReadFile
        s = self.files.get(path)
        return None if s is None else self.lua.table_from(json.loads(s), recursive=True)

    def begin(self, car=(0, 0, 0)):
        self.car(car)
        self.W.mission = LEVEL
        self.M.onClientPostStartMission(LEVEL)

    def car(self, p):
        self.W.car = p and self.lua.table(*map(float, p))

    def cam(self, p):
        self.W.cam = p and self.lua.table(*map(float, p))

    def frame(self, n=1, check=True):
        for _ in range(n):
            self.W.frame += 1
            self.W.ms += 1000 / 60
            self.M.onUpdate(1 / 60, 1 / 60, 1 / 60)
            assert self.may_fail or not self.logs("E"), self.logs("E")
            if check:
                self.hidden = self.W.check()

    def settle(self, limit=6000):
        for i in range(limit // 20):
            self.frame(20)
            s = self.status()
            if s["on"] and not (s["toMake"] or s["toDelete"] or s["tilesToRead"] or s["pausedForJump"]):
                return i * 20
        raise AssertionError("never done: %s" % s)

    def status(self):
        return dict(self.M.status())

    def near(self):
        return {o.f.shapeName for o in self.W.objs.values() if o.near}

    def want(self, *at, extra=0):
        """Shapes within r + extra of one of the places."""
        return {e["s"] for e in self.entries if min(math.dist(e["c"], p) for p in at) <= e["r"] + extra}

    def exact(self, *at):
        n = self.near()
        assert self.want(*at, extra=-16) <= n <= self.want(*at, extra=100 + 16), self.status()

    def logs(self, kind):
        return [m for m in self.W.logs.values() if m.startswith(kind)]

    def drive(self, a, b, kmh, dt=1 / 60):
        """The car from a to b; the most shapes that were missing inside their own distance after a frame."""
        n = int(math.dist(a, b) / (kmh * KMH) / dt)
        worst, t0 = 0, self.W.ms
        length = math.dist(a, b)
        s = 0.0
        while s < 1:                                 # a slow frame moves the car farther
            s = min(1, (self.W.ms - t0) / 1000 * kmh * KMH / length)
            p = [a[i] + (b[i] - a[i]) * s for i in range(3)]
            self.car(p)
            self.frame()
            if n and int(self.W.frame) % 15 == 0:
                near = self.near()
                worst = max(worst, sum(math.dist(e["c"], p) < e["r"] - 300 and e["s"] not in near for e in self.entries))
        return worst


def test_spawn_is_a_paused_burst():
    w = World()
    w.begin()
    w.frame(3)
    assert w.W.paused
    w.settle()
    assert not w.W.paused and w.W.toggles == 2
    w.exact((0, 0, 0))
    assert w.hidden == len({e["s"] for e in w.entries if e["n"]} & w.near())
    assert w.status()["jumps"] == 1 and not w.logs("W") and not w.logs("E")


def test_nothing_to_do_costs_nothing():
    w = World()
    w.begin()
    w.settle()
    made, reads, calls = w.W.made, w.W.reads, w.status()["bursts"]
    w.frame(600)
    w.car((8, 0, 0))                                 # under MOVE_M
    w.frame(600)
    assert (w.W.made, w.W.reads, w.status()["bursts"]) == (made, reads, calls)


def test_200_kmh():
    w = World()
    w.begin((-2500, 0, 0))
    w.settle()
    t = w.W.toggles
    worst = w.drive((-2500, 0, 0), (2500, 0, 0), 200)
    print("shapes missing inside their distance, worst:", worst, w.status()["near"])
    assert worst == 0                                # nothing came late
    assert w.W.toggles == t                          # and the game was never paused
    w.settle()
    w.exact((2500, 0, 0))
    assert w.W.deleted > 500


def test_back_and_forth_over_a_border():
    w = World()
    w.begin((300, 0, 0))
    w.settle()
    w.drive((300, 0, 0), (460, 0, 0), 60)
    w.settle()
    made = w.W.made, w.W.deleted
    for _ in range(6):                               # 90 m each way: inside the 100 m of hysteresis
        w.drive((460, 0, 0), (370, 0, 0), 60)
        w.drive((370, 0, 0), (460, 0, 0), 60)
    w.settle()
    assert (w.W.made, w.W.deleted) == made


def test_back_before_the_deletion():
    """Out of range and back at once: the near object that was waiting for its deletion stays, its far copy goes."""
    w = World()
    w.begin()
    w.settle()
    w.W.delMs = 1000                                 # one deletion a burst
    w.car((250, 0, 0))
    w.frame(40)
    w.car((0, 0, 0))
    w.settle()
    w.exact((0, 0, 0))
    assert w.hidden == len({e["s"] for e in w.entries if e["n"]} & w.near())


def test_teleport():
    w = World()
    w.begin((-2500, 0, 0))
    w.settle()
    w.car((2500, 0, 0))
    w.frame(8)
    assert w.W.paused
    w.settle()
    assert not w.W.paused
    w.exact((2500, 0, 0))
    assert w.status()["jumps"] == 2


def test_the_players_own_pause_stays():
    w = World()
    w.W.paused = True
    w.begin()
    w.settle()
    assert w.W.paused and w.W.toggles == 0
    w.exact((0, 0, 0))


def test_free_camera():
    """The camera far from the car: the shapes round both, no pause."""
    w = World()
    w.begin((-2500, 0, 0))
    w.cam((-2500, 0, 3))
    w.settle()
    t = w.W.toggles
    for x in range(-2500, 2001, 5):                  # 300 m/s
        w.cam((x, 0, 50))
        w.frame()
    w.settle()
    w.exact((-2500, 0, 0), (2000, 0, 50))
    w.cam((-2500, 0, 3))
    w.settle()
    w.exact((-2500, 0, 0))
    assert w.W.toggles == t
    w.cam((-2500, 0, 5000))                          # high up: all under the camera is far, the car's stay
    w.settle()
    w.exact((-2500, 0, 0))


def test_no_vehicle():
    w = World()
    w.begin(None)
    w.frame(200)                                     # neither car nor camera: nothing, and no error
    assert w.status()["on"] and not w.near()
    w.cam((0, 0, 100))
    w.settle()
    w.exact((0, 0, 100))
    assert w.W.toggles == 0
    w.car((1500, 0, 0))                              # the car comes: a spawn
    w.settle()
    w.car(None)                                      # and goes
    w.settle()
    w.exact((0, 0, 100))


def test_create_object_nil():
    w = World()
    w.W.createNil = True
    w.begin()
    w.frame(300)
    assert not w.near() and w.hidden == 0 and w.status()["failed"] > 100 and not w.W.paused
    assert len(w.logs("W")) <= 10                    # the log is not flooded
    w.W.createNil = False
    w.frame(1500)                                    # tried again after 5 s
    w.exact((0, 0, 0))


def test_it_gives_up_after_three_tries():
    w = World()
    w.W.registerError = True
    w.begin()
    w.frame(3000)
    calls = w.W.createCalls
    w.frame(3000)
    assert w.W.createCalls == calls and w.hidden == 0
    assert w.status()["on"]


def test_missing_shape_file():
    w = World()
    e = next(e for e in w.entries if e["n"] and e["s"] in w.want((0, 0, 0)))
    w.W.noFile = e["s"]
    w.begin()
    w.frame(3000)
    assert e["s"] not in w.near() and not w.W.farBy[e["s"]].hidden
    assert w.near() | {e["s"]} >= w.want((0, 0, 0))


def test_missing_far_object():
    w = World()
    e = next(e for e in w.entries if e["n"] and e["s"] in w.want((0, 0, 0)))
    w.W.farBy[e["s"]].delete(w.W.farBy[e["s"]])
    w.W.farBy[e["s"]] = None
    w.begin()
    w.settle()
    w.exact((0, 0, 0))
    assert w.status()["noFarCopy"] == 1 and len(w.logs("W")) == 1


def test_broken_tile_file():
    w = World(broken=("0_0",))
    del w.files["/levels/magliaso_pura/stream/t_1_0.json"]        # and one that is not there
    bad = json.loads(w.files["/levels/magliaso_pura/stream/t_-1_0.json"])
    lost = {e["s"] for e in w.entries if math.floor(e["c"][1] / 384) == 0 and math.floor(e["c"][0] / 384) in (0, 1)}
    lost |= {bad[0]["s"], bad[1]["s"]}
    bad[0]["p"], bad[1] = "here", 5
    w.files["/levels/magliaso_pura/stream/t_-1_0.json"] = json.dumps(bad)
    w.begin()
    w.settle()
    s = w.status()
    assert (s["badTiles"], s["badEntries"]) == (2, 2)
    assert w.want((0, 0, 0)) - lost <= w.near() and not w.near() & lost


@pytest.mark.parametrize("inside", (False, True))
def test_level_exit_in_a_burst(inside):
    """Between two bursts of the spawn's pause, or inside the engine's call that makes an object."""
    w = World()
    w.begin()
    w.frame(4)
    assert w.W.paused and w.near() and w.status()["toMake"]
    w.W.showFrames = 0
    if inside:
        w.W.onRegister = w.lua.eval("function(M) return function() W.onRegister = nil; M.onClientEndMission() end end")(w.M)
        w.frame(1)
        assert w.W.onRegister is None
    else:
        w.M.onClientEndMission()
    assert not w.near() and w.W.check() == 0 and not w.W.paused
    assert w.lua.globals().scenetree.findObject("mgs_stream") is None
    w.W.mission = ""
    w.frame(100)
    assert not w.near() and not w.status()["on"] and not w.logs("E")
    w.W.showFrames = 2
    w.begin()                                        # the level again
    w.settle()
    w.exact((0, 0, 0))


@pytest.mark.parametrize("clean", (True, False))
def test_reload(clean):
    """Ctrl+L; also when the old one could not tidy up."""
    w = World()
    w.begin()
    w.settle()
    w.W.showFrames = 0
    if clean:
        w.M.onExtensionUnloaded()
        assert not w.near() and w.W.check() == 0
    w.load()
    assert not w.near()
    w.frame(1, check=False)
    w.W.showFrames = 2
    w.settle()
    w.exact((0, 0, 0))
    assert w.status()["jumps"] == 1


def test_set_enabled():
    w = World()
    w.begin()
    w.settle()
    assert w.hidden > 100
    w.W.showFrames = 0
    s = dict(w.M.setEnabled(False))
    assert not s["on"] and s["why"] == "disabled"
    assert not w.near() and w.W.check() == 0
    w.car((1500, 0, 0))
    w.frame(300)
    assert not w.near()
    w.M.onClientPostStartMission(LEVEL)              # it stays off in the next level
    w.frame(300)
    assert not w.near()
    w.W.showFrames = 2
    w.M.setEnabled(True)
    w.settle()
    w.exact((1500, 0, 0))


def test_an_error_gives_the_far_copies_back():
    w = World()
    w.begin()
    w.settle()
    w.W.showFrames, w.may_fail = 0, True
    w.lua.execute("getPlayerVehicle = function() error('boom') end")
    w.frame(20)
    assert not w.near() and w.W.check() == 0 and not w.W.paused
    assert "boom" in w.status()["why"] and len(w.logs("E")) == 1
    w.frame(100)
    assert len(w.logs("E")) == 1


def test_other_levels():
    w = World()
    w.car((0, 0, 0))
    for p in ("/levels/italy/main.level.json", "/levels/magliaso_pura2/main.level.json", None):
        w.M.onClientPostStartMission(p)
        w.frame(50)
    assert w.W.reads == 0 and w.W.createCalls == 0 and not w.status()["on"]
    w.files.clear()                                  # a magliaso_pura that is not split
    w.M.onClientPostStartMission(LEVEL)
    w.frame(50)
    assert w.W.createCalls == 0 and w.status()["why"] == "no stream/index.json" and not w.logs("E")


def test_fields_rotation_scale():
    a = 0.7
    m = [math.cos(a), math.sin(a), 0, -math.sin(a), math.cos(a), 0, 0, 0, 1]      # rows: the axes of the object
    w = World(entries=[{"n": "mgs_0", "s": "/levels/magliaso_pura/a.cdae", "p": [1.5, 2, 3], "c": [1, 2, 3], "r": 500,
                        "u": 600, "m": m, "k": [1, 2, 3],
                        "f": {"instanceColor": [0, 0, 0, 1], "nightEmissive": "1", "useInstanceRenderData": True,
                              "collisionType": "Visible Mesh Final", "dynamic": True, "persistentId": "x"}}])
    w.begin()
    w.settle()
    o = next(o for o in w.W.objs.values() if o.near)
    assert dict(o.f) == {"shapeName": "/levels/magliaso_pura/a.cdae", "instanceColor": "0 0 0 1", "nightEmissive": "1",
                         "useInstanceRenderData": "1", "collisionType": "None", "dynamic": "true"}
    assert (o.pos.x, o.pos.y, o.pos.z) == (1.5, 2, 3) and (o.scale.x, o.scale.y, o.scale.z) == (1, 2, 3)
    assert list(o.q.values()) == pytest.approx([0, 0, -math.sin(a / 2), math.cos(a / 2)])
    far = w.W.farBy["/levels/magliaso_pura/a.cdae"]
    far.f.instanceColor = "1 0.8 0.6 1"              # sunset: the game lights the windows of the far copy
    w.frame(70)
    assert o.f.instanceColor == o.drawn == "1 0.8 0.6 1"


def test_quaternion():
    """The conjugate of the matrix' own quaternion, for every branch (as blocks.quat_conj_from_rows of the Ticino)."""
    np = pytest.importorskip("numpy")
    w = World(entries=[])
    rnd = np.random.default_rng(1)
    for i in range(200):
        q = rnd.normal(size=4) * [[1, 1, 1, 1], [9, 1, 1, .1], [1, 9, 1, .1], [1, 1, 9, .1]][i % 4]
        x, y, z, s = q / np.linalg.norm(q)
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * s), 2 * (x * z + y * s)],
                      [2 * (x * y + z * s), 1 - 2 * (x * x + z * z), 2 * (y * z - x * s)],
                      [2 * (x * z - y * s), 2 * (y * z + x * s), 1 - 2 * (x * x + y * y)]])
        got = np.array(w.M._quatOf(w.lua.table_from(R.T.ravel().tolist())))
        want = np.array([-x, -y, -z, s])
        assert min(abs(got - want).max(), abs(got + want).max()) < 1e-9


def test_view_scale():
    w = World()
    w.begin()
    w.settle()
    n = len(w.near())
    assert w.M.setViewScale(1.5) == 1.5
    w.settle()
    assert len(w.near()) > n
    far = [e for e in w.entries if math.dist(e["c"], (0, 0, 0)) < (e["r"] - 300) * 1.5 + 300]
    assert {e["s"] for e in far} <= w.near()
    w.M.setViewScale(1)
    w.settle()
    w.exact((0, 0, 0))


def test_view_scale_from_the_screen():
    w = World()
    w.lua.execute("RES = '3840 2160'; settings = {getValue = function(k) "
                  "return k == 'GraphicDisplayResolutions' and RES or nil end}")
    w.begin()
    assert w.status()["viewScale"] == 1.5
    assert w.M.setViewScale(1) == 1 and w.M.setViewScale(None) == 1.5
    for res, want in (("2560 1440", 1), ("1920 1080", 1), ("?", 1), (None, 1), ("7680 4320 x", 3)):
        w.lua.globals().RES = res
        assert w.M.setViewScale(None) == want
    w.lua.execute("settings = nil")
    assert w.M.setViewScale(None) == 1


def test_view_scale_from_the_mesh_quality():
    """Ultra: twice the distances, as the game's own $pref::TS::detailAdjust; a change in the options menu is followed."""
    w = World()
    w.lua.execute("Q, NAME = 2.0, 'Ultra'; VariableRegistry = {get = function(k) return k == '$pref::TS::detailAdjust' and Q or nil end}; "
                  "settings = {getValue = function(k) return ({GraphicDisplayResolutions = '2560 1440', GraphicMeshQuality = NAME})[k] end}")
    w.begin()
    w.settle()
    s, n = w.status(), len(w.near())
    assert (s["viewScale"], s["lines"], s["meshDetail"]) == (2, 1440, 2)
    assert {e["s"] for e in w.entries if math.dist(e["c"], (0, 0, 0)) < (e["r"] - 300) * 2 + 300} <= w.near()
    w.lua.execute("Q = '1.000000'")                  # Normal, chosen while driving
    w.frame(70)
    w.settle()
    assert w.status()["viewScale"] == 1 and len(w.near()) < n
    w.exact((0, 0, 0))
    w.lua.execute("VariableRegistry = nil")          # not readable: by the name of the setting
    w.frame(70)
    assert w.status()["viewScale"] == 2
    w.lua.execute("NAME = 'Low'")                    # never shorter than the files say
    w.frame(70)
    assert w.status()["viewScale"] == 1


def _pieces_world():
    es = []
    for i in range(60):
        s = [f"/levels/magliaso_pura/s{i}_{k}_near.cdae" for k in range(1, 5)] if i % 2 else f"/levels/magliaso_pura/s{i}.cdae"
        es.append({"n": None if i % 5 == 4 else f"mgs_{i}", "s": s, "p": [i * 50, 0, 0], "c": [i * 50.0, 0.0, 0.0], "r": 500,
                   "u": 600, "f": {"nightEmissive": "1"}})
    w = World(entries=es)
    return w, lambda x, d: {q for e in es if abs(e["c"][0] - x) < d for q in ([e["s"]] if isinstance(e["s"], str) else e["s"])}


def test_pieces():
    """A shape in four files: made over several frames, its far copy hidden only when all are there (World.check)."""
    w, want = _pieces_world()
    w.W.spawnMs = 25
    w.begin((0, 0, 0))
    w.settle()
    assert want(0, 484) <= w.near() <= want(0, 617)
    made0, most, last = w.W.made, 0, w.W.made
    for x in range(0, 2500, 1):
        w.car((x, 0, 0))
        w.frame()
        most, last = max(most, w.W.made - last), w.W.made
    w.settle()
    assert want(2499, 484) <= w.near() <= want(2499, 617)
    assert w.W.made > made0 and most == 1            # never two pieces of 25 ms in a frame
    w.W.showFrames = 0
    w.M.setEnabled(False)
    assert not w.near() and w.W.check() == 0


def _no_dynamic_left(w):
    w.frame(10)
    assert w.status()["swapsWaiting"] == 0
    return [o.f.shapeName for o in w.W.objs.values() if o.near and o.f.dynamic == "true"]


def test_dyn_swap():
    """DYN_SWAP: every near object made dynamic, then replaced by a static one; none stays dynamic, none is lost."""
    w = World()
    w.W.dynOk = True
    w.W.dynLate = True
    w.M.DYN_SWAP = True
    w.begin((-2500, 0, 0))
    w.settle()
    assert not _no_dynamic_left(w)
    w.exact((-2500, 0, 0))
    worst = w.drive((-2500, 0, 0), (2500, 0, 0), 200)
    assert worst == 0
    w.settle()
    assert not _no_dynamic_left(w)
    w.exact((2500, 0, 0))
    s = w.status()
    assert s["swapped"] > 500 and s["swapFailed"] == 0
    w.M.setEnabled(False)
    assert not w.near()


def test_dyn_swap_pieces():
    w, want = _pieces_world()
    w.W.dynOk = True
    w.W.dynLate = True
    w.M.DYN_SWAP = True
    w.begin((0, 0, 0))
    w.settle()
    for x in range(0, 2500, 2):
        w.car((x, 0, 0))
        w.frame()
    w.settle()
    assert not _no_dynamic_left(w)
    assert want(2499, 484) <= w.near() <= want(2499, 617)
    w.W.showFrames = 0
    w.M.setEnabled(False)
    assert not w.near() and w.W.check() == 0


def _objs(w):
    return [o for o in w.W.objs.values() if o.near]


def test_dyn_all():
    """DYN_ALL: every near object dynamic, the far copies follow as for static ones, nothing left at the end."""
    w = World()
    w.M.DYN_ALL = True
    w.begin((-2500, 0, 0))
    w.settle()
    w.exact((-2500, 0, 0))
    assert all(o.f["dynamic"] == "true" and o.f["castShadows"] is None for o in _objs(w))
    worst = w.drive((-2500, 0, 0), (2500, 0, 0), 200)
    assert worst == 0
    w.settle()
    w.exact((2500, 0, 0))
    s = w.status()
    assert s["dynAll"] and s["swapped"] == 0 and s["swapsWaiting"] == 0
    w.M.setEnabled(False)
    assert not w.near()


def test_set_mode():
    """setMode remakes every near object the new way; dynlow takes the shadows of the short-distance ones only."""
    w = World()
    w.W.dynOk = True
    w.begin((0, 0, 0))
    w.settle()
    assert _objs(w) and all(o.f["dynamic"] == "true" for o in _objs(w))      # the default
    w.M.setMode("static")
    w.settle()
    w.exact((0, 0, 0))
    assert all(o.f["dynamic"] == "false" for o in _objs(w))
    w.M.setMode("dynlow", 10 ** 9)
    w.settle()
    w.exact((0, 0, 0))
    assert _objs(w) and all(o.f["dynamic"] == "true" and o.f["castShadows"] == "false" for o in _objs(w))
    w.M.setMode("dynlow", 1)
    w.settle()
    assert all(o.f["castShadows"] is None for o in _objs(w))
    w.M.setMode("static")
    w.settle()
    w.exact((0, 0, 0))
    assert all(o.f["dynamic"] == "false" for o in _objs(w))
    w.M.setEnabled(False)
    assert not w.near()


def test_a_piece_that_is_missing():
    w, want = _pieces_world()
    w.W.noFile = "/levels/magliaso_pura/s3_3_near.cdae"
    w.begin((0, 0, 0))
    w.frame(3000)
    assert not any("/s3_" in s for s in w.near())    # not half a shape: the far copy alone
    assert not w.W.farBy["/levels/magliaso_pura/s3_1_near.cdae"].hidden and w.status()["near"] == len(w.near())


def test_the_level_ends_between_two_pieces():
    w, _ = _pieces_world()
    w.W.spawnMs = 120
    w.begin((0, 0, 0))
    w.frame(4)
    assert w.near() and w.status()["toMake"]
    w.W.showFrames = 0
    w.M.onClientEndMission()
    assert not w.near() and w.W.check() == 0


def test_night():
    """Near objects are drawn in their far copy's colour from the start; at dusk all of them change, those made between
    the dusk and the loader's next look too."""
    for off in range(0, 60, 7):
        w, _ = _pieces_world()
        w.begin((0, 0, 0))
        w.settle()
        assert {o.drawn for o in w.W.objs.values() if o.near and "s4" not in o.f.shapeName and "s9" not in o.f.shapeName} == {"0 0 0 1"}
        x = 0
        for i in range(600 + off):
            x += 28 / 60
            w.car((x, 0, 0))
            w.frame()
            if i == 200 + off:
                for f in w.W.farBy.values():
                    f.f.instanceColor = "1 0.8 0.6 1"
        near = [o for o in w.W.objs.values() if o.near and w.W.farOf[o.f.shapeName]]
        assert len(near) > 10 and {o.drawn for o in near} == {"1 0.8 0.6 1"}


STA = """
local base, req, n, was = simTimeAuthority, {}, 0, false       -- requests as in the game's simTimeAuthority.lua
base.pushPauseRequest = function(id) if req[id] then return end req[id] = true if n == 0 then was = base.getPause() end n = n + 1 base.pause(true) end
base.popPauseRequest = function(id) if not req[id] then return end req[id] = nil n = n - 1 if n == 0 and not was then base.pause(false) end end
"""


def test_a_menu_opened_during_the_pause():
    w = World()
    w.lua.execute(STA)
    w.W.spawnMs = 30
    w.begin()
    w.frame(3)
    assert w.W.paused
    w.lua.execute("simTimeAuthority.pushPauseRequest('menu')")
    w.settle()
    assert w.W.paused                                # the menu is still open
    w.lua.execute("simTimeAuthority.popPauseRequest('menu')")
    assert not w.W.paused


def test_somebody_ends_the_pause():
    w = World()
    w.lua.execute(STA)
    w.W.spawnMs = 30
    w.begin()
    w.frame(3)
    assert w.W.paused and w.status()["toMake"]
    w.W.paused = False
    for _ in range(300):                             # the car drives: the usual bursts, no pause again
        t = w.W.ms
        w.frame()
        assert w.W.ms - t < 1000 / 60 + M_BURST and not w.W.paused
    w.settle()
    w.exact((0, 0, 0))


M_BURST = 20 + 30                                    # BURST_MS, and the object begun before it was over


def test_a_camera_that_jumps_alone():
    w = World()
    w.begin((-2500, 0, 0))
    w.cam((-2500, 0, 3))
    w.settle()
    w.cam((2000, 0, 20))
    t = w.W.ms
    while w.W.ms - t < 200 or w.status()["missing"]:
        w.frame()
    assert w.W.ms - t < 3000 and not w.W.paused
    print("camera jump: nothing missing after", round(w.W.ms - t), "ms")


def test_saving_in_the_world_editor():
    w = World()
    w.begin()
    w.settle()
    n = w.hidden
    w.W.showFrames = 0
    w.M.onEditorBeforeSaveLevel()
    assert n > 100 and w.W.check() == 0
    w.M.onEditorAfterSaveLevel()
    assert w.W.check() == n


def test_the_two_layers_meet_for_a_few_frames_only():
    """Driving: a far copy and its near object are drawn together for a moment, also when many wait for deletion."""
    w = World()
    w.begin((-2500, 0, 0))
    w.settle()
    w.W.delMs = 3
    both, worst = {}, 0
    for x in range(-2500, 0, 2):                     # 120 m/s
        w.car((x, 0, 0))
        w.frame()
        near = w.near()
        for e in w.entries:
            two = e["n"] and e["s"] in near and not w.W.farBy[e["s"]].hidden
            both[e["s"]] = both.get(e["s"], 0) + 1 if two else 0
        worst = max(worst, max(both.values()))
    assert w.W.deleted > 100 and worst <= 30, worst


def test_mod_script():
    lua = LuaRuntime()
    lua.execute("L = {}; function setExtensionUnloadMode(n, m) L[#L + 1] = n .. ' ' .. m end "
                "function load(n) L[#L + 1] = n end")
    with open(MODSCRIPT, encoding="utf-8") as f:
        lua.eval("loadstring")(f.read())()
    assert list(lua.globals().L.values()) == ["magliaso_stream manual", "magliaso_stream"]
