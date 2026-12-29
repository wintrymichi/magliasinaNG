"""spawns.py (spawn points onto a free lane), collision.read_cell, worldmap.minimap_roads and the Lua minimap that
reads its file (lupa's LuaJIT)."""
import math
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import collision  # noqa: E402
import spawns  # noqa: E402
import worldmap  # noqa: E402

MOD_LUA = os.path.join(os.path.dirname(HERE), "mod", "lua", "ge", "extensions")


# ------------------------------------------------------------------ collision cells
def test_read_cell_round_trip():
    P = np.array([[1.0, 2.0, 300.0], [10.0, 2.0, 300.5], [1.0, 20.0, 301.0], [70.0, -5.0, 299.0]])
    T = np.array([[0, 1, 2], [1, 3, 2]])
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "c.bin")
        collision.write_cell(p, 0.0, 0.0, {"ASPHALT": [(P, T)]}, ["default", "ASPHALT"])
        got = collision.read_cell(open(p, "rb").read(), 0.0, 0.0)
    assert len(got) == 1 and got[0][0] == 1
    g, Q, TT = got[0]
    tri = np.sort(Q[TT].reshape(-1, 3), axis=0)
    assert np.allclose(tri, np.sort(P[T].reshape(-1, 3), axis=0), atol=0.006)


# ------------------------------------------------------------------ spawn points
def _quad(x0, y0, x1, y1, z):
    return [[(x0, y0, z), (x1, y0, z), (x1, y1, z)], [(x0, y0, z), (x1, y1, z), (x0, y1, z)]]


def _box(x0, y0, x1, y1, z0, z1):
    """A house: 4 walls and a roof."""
    t = []
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for (ax, ay), (bx, by) in zip(c, c[1:] + c[:1]):
        t += [[(ax, ay, z0), (bx, by, z0), (bx, by, z1)], [(ax, ay, z0), (bx, by, z1), (ax, ay, z1)]]
    return t + _quad(x0, y0, x1, y1, z1)


def _scene():
    """A main road along y = 0 (x 0..200, 8 m, two-way), a 4 m Strasse (0.8) along y = 40 over a cobbled square with a
    house whose wall stands 1 m from its line; asphalt under the main road, cobbles under the square."""
    roads = [
        {"name": "main", "class": "DecalRoad", "drivability": 1.0,
         "nodes": [[x, 0.0, 100.0, 8.0] for x in range(0, 201, 10)]},
        {"name": "lane", "class": "DecalRoad", "drivability": 0.8,
         "nodes": [[x, 40.0, 100.0, 4.5] for x in range(60, 141, 10)]},
    ]
    asphalt = np.array(_quad(-20, -6, 220, 6, 100.0))
    cobble = np.array(_quad(50, 20, 150, 60, 100.0))
    house = np.array(_box(90, 41, 120, 55, 100.0, 110.0))
    tris = [("ASPHALT", asphalt), ("COBBLESTONE", cobble), ("default", house)]

    def cells(i, j):
        if (i, j) != (0, 0):
            return []
        out = []
        for g, Q in tris:
            P = Q.reshape(-1, 3)
            out.append((g, P, np.arange(len(P)).reshape(-1, 3)))
        return out
    return roads, cells


def _sp(x, y, z, theta):
    return {"name": "s", "class": "SpawnSphere", "position": [x, y, z], "rotationMatrix": spawns._rot(theta)}


def test_spawn_by_a_wall_moves_to_the_main_road():
    roads, cells = _scene()
    sp = _sp(105.0, 40.0, 100.8, math.pi)          # on the 4 m Strasse, the house wall 1 m beside it
    rep = spawns.relocate([sp], roads, spawns.Ground(cells, (0.0, 0.0), 64.0))
    assert rep["status"] == {"moved": 1}
    x, y, z = sp["position"]
    assert abs(y - (-2.0)) < 0.01                    # the right-hand lane of the 8 m road going east (+x): y = -w/4
    assert abs(z - 100.8) < 1e-6
    th = spawns.heading(sp["rotationMatrix"])
    assert abs(math.cos(th) - 1) < 1e-6              # facing east, along the road's nodes
    assert spawns.JUNCTION_M <= x <= 200 - spawns.END_M


def test_spawn_on_a_clear_road_stays_on_its_lane():
    roads, cells = _scene()
    sp = _sp(100.0, 0.0, 100.8, 0.0)
    spawns.relocate([sp], roads, spawns.Ground(cells, (0.0, 0.0), 64.0))
    x, y, _ = sp["position"]
    assert (abs(x - 100) < 1e-6, abs(y + 2.0) < 1e-6) == (True, True)


def test_check_sees_the_wall_and_the_cobbles():
    roads, cells = _scene()
    g = spawns.Ground(cells, (0.0, 0.0))
    ok, why, _ = spawns.check(g, 105.0, 40.0, 100.0, 0.0)
    assert not ok
    ok, why, _ = spawns.check(g, 75.0, 30.0, 100.0, 0.0)        # open square, no wall: cobbles only
    assert not ok and "asphalt" in why
    ok, why, zs = spawns.check(g, 100.0, -2.0, 100.0, 0.0)
    assert ok and abs(zs - 100.0) < 1e-6


def test_heading_round_trip():
    for th in (0.0, 1.0, -2.5, math.pi / 2):
        got = spawns.heading(spawns._rot(th))
        assert abs(math.atan2(math.sin(got - th), math.cos(got - th))) < 1e-9


# ------------------------------------------------------------------ the HUD minimap
def _lua():
    from lupa import luajit21
    rt = luajit21.LuaRuntime(encoding=None)
    rt.execute(("package.path = '%s/?.lua;' .. package.path" % MOD_LUA).encode())
    rt.execute(b"log = function() end")
    return rt


def test_minimap_file_read_by_the_lua():
    roads = [{"class": "DecalRoad", "drivability": 1.0, "nodes": [[-700.0 + 5 * k, 30.0 + 0.5 * k, 0, 6] for k in range(300)]},
             {"class": "DecalRoad", "drivability": 0.5, "nodes": [[10.0, 10.0, 0, 4], [12.0, 600.0, 0, 4]]},
             {"class": "DecalRoad", "drivability": 0.1, "nodes": [[300.0, -200.0, 0, 3], [301.0, -150.0, 0, 3]]}]
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "roads.bin")
        rep = worldmap.minimap_roads(roads, p, tol=0.5)
        data = open(p, "rb").read()
    assert rep["roads"] == 3
    rt = _lua()
    mm = rt.eval(b"require('ticino/minimap')")
    assert mm.load(data)
    segs = []
    n = mm.each(0.0, 0.0, 5000.0, lambda x1, y1, x2, y2, c: segs.append((x1, y1, x2, y2, c)))
    assert n == len(segs) > 0
    S = np.array(segs)
    # every road is there end to end, in its class, to the decimetre
    for (x, y), cls in (((-700.0, 30.0), 1), ((795.0, 179.5), 1), ((12.0, 600.0), 2), ((300.0, -200.0), 3)):
        d = np.minimum(np.hypot(S[:, 0] - x, S[:, 1] - y), np.hypot(S[:, 2] - x, S[:, 3] - y))
        k = int(np.argmin(d))
        assert d[k] < 0.08 and S[k, 4] == cls
    # a small query gets only the cells round it
    few = []
    mm.each(300.0, -180.0, 10.0, lambda *a: few.append(a))
    assert 0 < len(few) < len(segs)


def test_minimap_hook_draws_our_roads():
    roads = [{"class": "DecalRoad", "drivability": 1.0, "nodes": [[0.0, 0.0, 0, 6], [100.0, 0.0, 0, 6]]}]
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "roads.bin")
        worldmap.minimap_roads(roads, p)
        rt = _lua()
        rt.execute(("""
            readFile = function(path) local f = io.open('%s', 'rb') local s = f:read('*a') f:close() return s end
            stock = 0
            ui_apps_minimap_roads = { drawRoads = function() stock = stock + 1 end }
            ui_apps_minimap_utils = {
              getStyleColorSet = function() return { d = { color = 'c1', colorLow = 'c2', colorLowest = 'c3' } } end,
              getDefaultStyleColorSet = function() return 'd' end,
              colors = { roadBgTransparentBlack = 'bg' },
              getWorldToMapTransform = function() return 1, 0, 0, 1, 0, 0 end }
            package.preload['ui/apps/minimap/layers'] = function() return { ROADS_FG = 1, ROADS_BG = 2 } end
            lines = {}
            td = { lineRoundEndWithBackground = function(self, x1, y1, x2, y2, w, wb, col)
              lines[#lines + 1] = { x1, y1, x2, y2, col } end }
            mm = require('ticino/minimap')
            hooked = mm.hook()
            ui_apps_minimap_roads.drawRoads(nil, 200, td, {}, { x = 50, y = 0 }, 1, 1)
        """ % p).encode())
        g = rt.globals()
        assert g.hooked and g.stock == 0
        ln = g.lines
        # the game's td is a userdata: with a check for a table only the stock function drew (PC 2026-12-23)
        rt.execute(b"local u = newproxy(true) getmetatable(u).__index = td "
                   b"ui_apps_minimap_roads.drawRoads(nil, 200, u, {}, { x = 50, y = 0 }, 1, 1)")
        assert g.stock == 0 and len(ln) == 2
        assert abs(ln[1][1] - 0.0) < 0.06 and abs(ln[1][3] - 100.0) < 0.06 and ln[1][5] == b"c1"
        # no td of the stock kind (the streamer's prebuild call): the stock function
        rt.execute(b"ui_apps_minimap_roads.drawRoads(nil, 100, {}, {}, { x = 0, y = 0 }, 1, 1)")
        assert g.stock == 1
        rt.execute(b"mm.unhook()")
        rt.execute(b"ui_apps_minimap_roads.drawRoads(nil, 100, td, {}, { x = 0, y = 0 }, 1, 1)")
        assert g.stock == 2


def test_large_textures_kept():
    """texwarm: the materials of keep_mats.json get quads that go under the ground after the warm-up and stay."""
    rt = _lua()
    rt.execute(b"""
        log = function() end
        local V = {}
        V.__index = { normalized = function(a) return a end }
        V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
        V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
        V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
        vec3 = function(x, y, z) return setmetatable({ x = x, y = y, z = z }, V) end
        core_camera = { getPosition = function() return vec3(0, 0, 100) end, getForward = function() return vec3(0, 1, 0) end }
        objs, n = {}, 0
        createObject = function()
          n = n + 1
          local id = n
          local o = { registerObject = function() end, createMesh = function(self, m) self.mat = m[1][1].material end,
                      getID = function() return id end, setPosition = function(self, p) self.p = p end,
                      delete = function() objs[id] = nil end }
          objs[id] = o
          return o
        end
        scenetree = { findObjectById = function(id) return objs[id] end }
        FS = { findFiles = function() return {} end }
        readFile = function(p) return p:find('keep_mats', 1, true) and 'x' or nil end
        jsonDecode = function() return { 'a', 'b' } end
        tw = require('ticino/texwarm')
        tw.GAME_SHAPES = {}
        tw.start('ticino')
        ran = tw.running()
        front = false
        for i = 1, tw.FRAMES + 2 do tw.step() if i == 1 then front = objs[1].p.y == 6 end end
        z, still, parked = objs[2].p.z, tw.running(), tw.keepStats().parked
        tw.keepClear()
        left = next(objs) == nil
    """)
    g = rt.globals()
    assert g.ran and g.front and not g.still and g.parked and g.left
    assert g.z == 100 - 3000


def test_warm_up_takes_dds_materials():
    """texwarm.list: a material with DDS maps only is warmed too (2026-12-23: 214 of 396 were left out); DDS false: as
    before; no map, a sign or a prop: never."""
    rt = _lua()
    rt.execute(b"""
        FS = { findFiles = function() return { '/levels/ticino/art/shapes/a/main.materials.json',
                                               '/levels/ticino/art/shapes/signs/main.materials.json' } end }
        jsonReadFile = function(p)
          if p:find('signs', 1, true) then return { s = { class = 'Material', Stages = { { baseColorMap = 's.dds' } } } } end
          return { dds = { class = 'Material', Stages = { { baseColorMap = '/x/a.color.DDS' }, {} } },
                   png = { class = 'Material', Stages = { { baseColorMap = '/x/a.dds', normalMap = '/x/b.png' } } },
                   none = { class = 'Material', Stages = { { roughnessFactor = 1 } } } }
        end
        tw = require('ticino/texwarm')
        tw.GAME_SHAPES = {}
        new = table.concat(tw.list('ticino'), ' ')
        tw.DDS = false
        old = table.concat(tw.list('ticino'), ' ')
    """)
    assert rt.globals().new == b"dds png" and rt.globals().old == b"png"


def test_shapes_warmed_and_kept():
    """texwarm.SHAPES: in front of the camera during the warm-up, then under the ground, deleted at the level's end."""
    rt = _lua()
    rt.execute(b"""
        local V = {}
        V.__index = { normalized = function(a) return a end }
        V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
        V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
        V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
        vec3 = function(x, y, z) return setmetatable({ x = x, y = y, z = z }, V) end
        core_camera = { getPosition = function() return vec3(0, 0, 100) end, getForward = function() return vec3(0, 1, 0) end }
        objs, n = {}, 0
        createObject = function(class)
          n = n + 1
          local id = n
          local o = { class = class, f = {}, registerObject = function() end, getID = function() return id end,
                      setField = function(self, k, _, v) self.f[k] = v end,
                      setPosition = function(self, p) self.p = p end, delete = function() objs[id] = nil end }
          objs[id] = o
          return o
        end
        scenetree = { findObjectById = function(id) return objs[id] end }
        FS = { findFiles = function() return {} end }
        readFile = function() return nil end
        tw = require('ticino/texwarm')
        tw.GAME_SHAPES = {}
        tw.SHAPES = { '/levels/ticino/c.cdae' }
        tw.start('ticino')
        ran, shape = tw.running(), objs[1].f.shapeName
        tw.step()
        front = objs[1].p.y
        while tw.step() do end
        under = objs[1].p.z
        tw.keepClear()
        left = next(objs) == nil
    """)
    g = rt.globals()
    assert g.ran and g.shape == b"/levels/ticino/c.cdae" and g.front == 250 and g.under == 100 - 3000 and g.left


def test_sign_pages_come_one_at_a_time_and_stay():
    """texwarm: a shop front waits until its large sign textures were drawn, one every ROLL_BIG_EVERY frames; their quads
    stay (HOLD_MB), the longest unused go first, and a shape whose texture went is held again. HOLD_MB 0: as before."""
    rt = _lua()
    rt.execute(b"""
        log = function() end
        local V = {}
        V.__index = { normalized = function(a) return a end }
        V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
        V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
        V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
        vec3 = function(x, y, z) return setmetatable({ x = x, y = y, z = z }, V) end
        core_camera = { getPosition = function() return vec3(0, 0, 100) end, getForward = function() return vec3(0, 1, 0) end }
        objs, n, live = {}, 0, 0
        createObject = function()
          n = n + 1
          local id = n
          local o = { registerObject = function() end, createMesh = function() end, getID = function() return id end,
                      setPosition = function(self, p) self.p = p end,
                      delete = function() objs[id] = nil; live = live - 1 end }
          objs[id] = o
          live = live + 1
          return o
        end
        scenetree = { findObjectById = function(id) return objs[id] end }
        local F = { ['/levels/ticino/z/a/shopfronts/shop_front_1.cdae'] = 'x mp_a mp_b mp_c wood',
                    ['/levels/ticino/z/a/shopfronts/shop_front_2.cdae'] = 'x mp_d mp_e' }
        readFile = function(p) return F[p] or (p:find('roll_mats', 1, true) and 'x') or nil end
        jsonDecode = function() return { mp_a = 6e6, mp_b = 6e6, mp_c = 6e6, mp_d = 6e6, mp_e = 6e6 } end
        one, two = '/levels/ticino/z/a/shopfronts/shop_front_1.cdae', '/levels/ticino/z/a/shopfronts/shop_front_2.cdae'
        tw = require('ticino/texwarm')
        tw.GAME_SHAPES = {}
        T = 0
        local clock = function() return T end
        function wait(shape)
          local f, most = 0, 0
          while not tw.shapeReady(shape, clock) do
            most = math.max(most, tw.roll())
            f, T = f + 1, T + 11
            if f > 500 then error('never ready') end
          end
          return f, most
        end
        tw.HOLD_MB = 19
        tw.rollInit('ticino')
        f1, most = wait(one)
        kept1, under = live, objs[1].p.z
        again = tw.shapeReady(one, clock)
        for _ = 1, 100 do tw.roll() end
        f2 = wait(two)                      -- two more pages: over HOLD_MB, two of the first go
        kept2 = live
        for _ = 1, 100 do tw.roll() end
        f3 = wait(one)
        waits = tw.rollStats().timeouts
        tw.rollClear()
        left = next(objs) == nil
        tw.HOLD_MB = 0
        tw.rollInit('ticino')
        old = tw.shapeReady(one, clock)
    """)
    g = rt.globals()
    assert g.most == 1 and 3 * 2 <= g.f1 <= 15
    assert g.kept1 == 3 and g.under == 100 - 3000 and g.again
    assert g.f2 > 0 and g.kept2 == 3 and g.f3 > 0 and g.waits == 0 and g.left and g.old


def test_every_kind_of_material_is_drawn_at_the_start():
    """texwarm.KINDS: the shapes of warm_shapes.json in front of the camera, then under the ground; KINDS false: none."""
    rt = _lua()
    rt.execute(b"""
        log = function() end
        local V = {}
        V.__index = { normalized = function(a) return a end }
        V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
        V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
        V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
        vec3 = function(x, y, z) return setmetatable({ x = x, y = y, z = z }, V) end
        core_camera = { getPosition = function() return vec3(0, 0, 100) end, getForward = function() return vec3(0, 1, 0) end }
        objs, n = {}, 0
        createObject = function()
          n = n + 1
          local id = n
          local o = { f = {}, registerObject = function() end, getID = function() return id end,
                      setField = function(self, k, _, v) self.f[k] = v end,
                      setPosition = function(self, p) self.p = p end, delete = function() objs[id] = nil end }
          objs[id] = o
          return o
        end
        scenetree = { findObjectById = function(id) return objs[id] end }
        FS = { findFiles = function() return {} end }
        readFile = function(p) return p:find('warm_shapes', 1, true) and 'x' or nil end
        jsonDecode = function() return { '/k1.cdae', '/k2.cdae' } end
        tw = require('ticino/texwarm')
        tw.GAME_SHAPES = {}
        tw.start('ticino')
        tw.step()
        y, z1, z2, name = objs[1].p.y, objs[1].p.z, objs[2].p.z, objs[2].f.shapeName
        while tw.step() do end
        under = objs[1].p.z
        tw.keepClear()
        left = next(objs) == nil
        tw.KINDS = false
        tw.start('ticino')
        off = not tw.running()
    """)
    g = rt.globals()
    assert g.y == 7 and g.z1 < 100 < g.z2 and g.name == b"/k2.cdae" and g.under == 100 - 3000 and g.left and g.off


def test_the_shapes_of_the_game_are_loaded_at_the_start_and_kept():
    """texwarm.GAME_SHAPES: every one is drawn in front of the camera, then stays under the ground until keepClear."""
    rt = _lua()
    rt.execute(b"""
        log = function() end
        local V = {}
        V.__index = { normalized = function(a) return a end }
        V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
        V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
        V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
        vec3 = function(x, y, z) return setmetatable({ x = x, y = y, z = z }, V) end
        core_camera = { getPosition = function() return vec3(0, 0, 100) end, getForward = function() return vec3(0, 1, 0) end }
        objs, n = {}, 0
        createObject = function()
          n = n + 1
          local id = n
          local o = { f = {}, registerObject = function() end, getID = function() return id end,
                      setField = function(self, k, _, v) self.f[k] = v end,
                      setPosition = function(self, p) self.p = p end, delete = function() objs[id] = nil end }
          objs[id] = o
          return o
        end
        scenetree = { findObjectById = function(id) return objs[id] end }
        FS = { findFiles = function() return {} end }
        readFile = function() return nil end
        tw = require('ticino/texwarm')
        local function count(at)
          local c, seen = 0, {}
          for _, o in pairs(objs) do
            if at(o.p) and not seen[o.f.shapeName] then c, seen[o.f.shapeName] = c + 1, true end
          end
          return c
        end
        tw.start('ticino')
        tw.step()
        shown = count(function(p) return p.y == 25 and math.abs(p.z - 100) < 12 end)
        while tw.step() do end
        kept = count(function(p) return p.z == 100 - 3000 end)
        tw.keepClear()
        left = next(objs) == nil
        tw.GAME_SHAPES = {}
        tw.start('ticino')
        off = not tw.running()
    """)
    g = rt.globals()
    assert g.shown == 8 and g.kept == 8 and g.left and g.off
