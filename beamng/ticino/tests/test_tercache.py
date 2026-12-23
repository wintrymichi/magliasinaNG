"""tercache.lua (the names of the game's cooked terrain textures) and the helper's encode_dds.

The pairs come from beamng.log of our flights of 2026-12-23: the PNG given to the material and the file the game made."""
import io
import json
import os
import re
import subprocess
import sys
import time

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "helper"))
import test_bc7  # noqa: E402
import test_ter_pieces as tp  # noqa: E402
import ticino_helper as th  # noqa: E402

AO = "/levels/ticino/art/terrains/w/t_white_ao.png"
PAIRS = [("/temp/ticino/helper/h6_6912_6400.png", "6A3107FDF5777F9F"),
         ("/temp/ticino/helper/h1_6912_5888.png", "5A63C49D4AED6E80"),
         ("/temp/ticino/helper/h27_6912_8960.png", "EC90ACB3558EA7E0")]


def xxh64(d):
    """Plain XXH64, seed 0 (the specification), to compare tercache.lua at every length."""
    P = (0x9E3779B185EBCA87, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 0x85EBCA77C2B2AE63, 0x27D4EB2F165667C5)
    m = 2 ** 64 - 1

    def rot(x, r):
        return (x << r | x >> 64 - r) & m

    def rnd(a, v):
        return rot((a + v * P[1]) & m, 31) * P[0] & m
    i, n = 0, len(d)
    if n >= 32:
        v = [(P[0] + P[1]) & m, P[1], 0, -P[0] & m]
        while i + 32 <= n:
            v = [rnd(a, int.from_bytes(d[i + 8 * k:i + 8 * k + 8], "little")) for k, a in enumerate(v)]
            i += 32
        h = sum(rot(a, r) for a, r in zip(v, (1, 7, 12, 18))) & m
        for a in v:
            h = ((h ^ rnd(0, a)) * P[0] + P[3]) & m
    else:
        h = P[4]
    h = (h + n) & m
    while i + 8 <= n:
        h = (rot(h ^ rnd(0, int.from_bytes(d[i:i + 8], "little")), 27) * P[0] + P[3]) & m
        i += 8
    if i + 4 <= n:
        h = (rot(h ^ int.from_bytes(d[i:i + 4], "little") * P[0] & m, 23) * P[1] + P[2]) & m
        i += 4
    for b in d[i:]:
        h = rot(h ^ b * P[4] & m, 11) * P[0] & m
    h = (h ^ h >> 33) * P[1] & m
    h = (h ^ h >> 29) * P[2] & m
    return "%016x" % (h ^ h >> 32)


def lua_hash():
    lupa = pytest.importorskip("lupa.luajit21")
    lua = lupa.LuaRuntime(encoding=None)
    lua.execute(b"package.path = '" + os.path.join(HERE, "../mod/lua/ge/extensions/?.lua").encode() + b";' .. package.path")
    return lua.eval(b"require('ticino/tercache').hash")


def test_names():
    h = lua_hash()
    for png, name in PAIRS:
        assert h((png * 3 + AO).encode()).decode().upper() == name
    rng = np.random.default_rng(2)
    for n in list(range(0, 80)) + [200, 333]:
        d = rng.integers(0, 256, n, "u1").tobytes()
        assert h(d).decode() == xxh64(d), n


def test_helper_dds():
    from PIL import Image
    n = 256
    y, x = np.mgrid[0:n, 0:n]
    a = np.stack([90 + 30 * np.sin(x / 19), 100 + 20 * np.cos(y / 23), 60 + 15 * np.sin((x + y) / 31)], -1)
    a = np.clip(a + np.random.default_rng(1).normal(0, 4, (n, n, 1)), 0, 255).astype("u1")
    a[:40] = (91, 104, 60)
    t = time.time()
    d = th.encode_dds(a)
    print("%.0f ms" % (1000 * (time.time() - t)))
    pytest.importorskip("lupa")
    lua = test_bc7.encode(a)[0]
    assert len(d) == 87556 and d[:148] == lua[:148]
    im = np.asarray(Image.open(io.BytesIO(d)).convert("RGBA"))
    assert (im[..., 3] == 255).all() and test_bc7.psnr(im[..., :3], a) > 38
    # the same file as bc7.lua's but for roundings
    same = np.frombuffer(d, "u1") == np.frombuffer(lua, "u1")
    assert same.mean() > 0.97, same.mean()


def _drive(tmp_path, mode, window, prof="cache_probe.lua", extra=None):
    """The simulated drive: at every move the cooked map stands in the cache under the material's own name, newer than
    its PNG; nothing is left there but the last windows'."""
    pytest.importorskip("lupa")
    if mode != "lua" and window == 512:
        pytest.skip("a 512 window is not the helper's")
    root = str(tmp_path)
    tp.make_level(root)
    env = {"REALTIME": "1", "SIMCLOCK": ""} if mode != "lua" else {}
    env["PROF"] = os.path.join(HERE, prof)
    env.update(extra or {})
    if mode == "lua":
        env.pop("REALTIME", None)
    s = {"baseCache": True, "helper": mode != "lua", "level": {"window": window}}
    p = None
    if mode != "lua":
        code = "import sys; sys.path.insert(0, %r); import ticino_helper as t\n" % os.path.join(HERE, "..", "helper")
        if mode == "old helper":
            code += "t.encode_dds = lambda rgb: None\n"
        code += "sys.argv = ['x', '--user', %r]; t.main()" % root
        p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        time.sleep(2)
    try:
        r = tp.run(root, s, env, 40)
    finally:
        if p:
            p.terminate()
            out = p.communicate()[0].decode()
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-1500:]
    m = re.search(r"cache probe: (\d+) moves, (\d+) good, (\d+) by the helper, (\d+) left", r.stdout)
    assert m, r.stdout[-1500:]
    moves, good, helped, left = map(int, m.groups())
    print(mode, window, m.group(0))
    assert moves >= 2 and good == moves and left <= moves + 1
    assert (helped >= 2) == (mode != "lua"), out if p else ""
    return r.stdout


@pytest.mark.parametrize("window", [1024, 512])
@pytest.mark.parametrize("mode", ["lua", "helper", "old helper"])
def test_drive(tmp_path, mode, window):
    _drive(tmp_path, mode, window)


def test_level_files():
    lupa = pytest.importorskip("lupa.luajit21")
    lua = lupa.LuaRuntime()
    lua.execute("package.path = '%s;' .. package.path" % os.path.join(HERE, "../mod/lua/ge/extensions/?.lua"))
    f = lua.eval("""function() local m = { class = 'TerrainMaterial', internalName = 'Grass', baseColorBaseTex = 'a', aoBaseTex = 'b',
      normalBaseTex = 'n', roughnessBaseTex = 'r', heightBaseTex = 'h', baseColorDetailTex = 'c', aoDetailTex = 'd' }
      local t = require('ticino/tercache'); local all = t.levelFiles({ x = m, y = m, z = { class = 'Other' } }, {})
      return #all, #t.levelFiles({ m }, { Grass = 'k' }), all[1] end""")
    n, k, one = f()
    assert (n, k) == (3, 2)
    names = {xxh64(b"aaab"), xxh64(b"cccd"), xxh64(b"rhnn")}
    assert one.split("/")[-1][:-4] in names and json.dumps(one).startswith('"/temp/art/terrainmaterialcache/')


def test_keep_quads():
    """terkeep.lua: one quad a cache file that is there, shown a moment, parked under the ground, all deleted at the end."""
    lupa = pytest.importorskip("lupa.luajit21")
    lua = lupa.LuaRuntime()
    lua.execute("package.path = '%s;' .. package.path" % os.path.join(HERE, "../mod/lua/ge/extensions/?.lua"))
    n, live, low, left, waited = lua.eval("""function()
      local V = {}; V.__index = V
      function vec3(x, y, z) return setmetatable({ x = x, y = y, z = z }, V) end
      V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
      V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
      V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
      function V:normalized() return self end
      local objs, id, there = {}, 0, false
      function createObject(c) id = id + 1; local o = { c = c, id = id, f = {} }; objs[id] = o
        function o:setField(k, _, v) self.f[k] = v end; function o:registerObject() end; function o:getID() return self.id end
        function o:createMesh() end; function o:setPosition(p) self.p = p end; function o:delete() objs[self.id] = nil end
        return o end
      scenetree = { findObjectById = function(i) return objs[i] end }
      core_camera = { getPosition = function() return vec3(0, 0, 100) end, getForward = function() return vec3(0, 1, 0) end }
      FS = { fileExists = function(_, p) return there or p == 'a' end }
      function log() end
      local k = require('ticino/terkeep')
      k.start({ 'a', 'b', 'c' })
      for _ = 1, 400 do k.step() end
      local waited = id == 0
      there = true
      for _ = 1, 200 do k.step() end
      local live, low = 0, 0
      for _, o in pairs(objs) do live = live + 1; if o.p and o.p.z < -2000 then low = low + 1 end end
      local n = k.stats().done and k.stats().n
      k.clear()
      return n, live, low, next(objs) == nil, waited end""")()
    assert (n, live, low, left, waited) == (3, 6, 3, True, True)


def test_failed_write():
    """A cache file cut short is taken away again: the game cooks the PNG itself."""
    lupa = pytest.importorskip("lupa.luajit21")
    lua = lupa.LuaRuntime()
    lua.execute("package.path = '%s;' .. package.path" % os.path.join(HERE, "../mod/lua/ge/extensions/?.lua"))
    ok, left = lua.eval("""function()
      local t, disk, n = require('ticino/tercache'), {}, 0
      FS = { directoryExists = function() return true end, removeFile = function(_, p) disk[p] = nil end }
      io.open = function(p, m) return { close = function() end, read = function() return disk[p] end,
        write = function(f, d) n = n + 1; disk[p] = n == 2 and d:sub(1, 3) or d; return f end } end
      local ok = pcall(t.put, 'x.png', { 'a', 'b' }, 'whole data')
      return ok, next(disk) ~= nil end""")()
    assert (ok, left) == (False, False)


@pytest.mark.parametrize("name", ["W_cache", "W_cache_tenute", "W_cache_512", "W_cache_512_tenute"])
def test_variants(tmp_path, name):
    """The variant files as the PC kit gives them (ticino_stream_cfg.json, not settings/ticino.json) switch the thing on."""
    pytest.importorskip("lupa")
    tp.make_level(str(tmp_path))
    cfg = open(os.path.join(HERE, "game/pari/varianti", name + ".json")).read()
    r = tp.run(str(tmp_path), {"helper": False}, {"CFG": cfg, "LOGI": "1", "PROF": os.path.join(HERE, "cache_probe.lua")}, 40)
    assert r.returncode == 0, r.stderr[-1500:]
    assert "terrain move: base map cache, textures kept %s" % str("tenute" in name).lower() in r.stdout
    moves, good = map(int, re.search(r"cache probe: (\d+) moves, (\d+) good", r.stdout).groups())
    assert moves >= (5 if "512" in name else 2) and good == moves


@pytest.mark.parametrize("mode", ["lua", "old helper"])
def test_longest_step(tmp_path, mode):
    """Blocks as slow as out of a zip on the PC: no frame of the window's files is far over its budget (4 ms)."""
    out = _drive(tmp_path, mode, 1024, "slow_blocks.lua", {"LOGI": "1"})
    steps = re.findall(r"move: window .*?longest ([\d.]+): (.*?)\)", out)
    print(mode, steps)
    assert len(steps) >= 2
    assert max(float(ms) for ms, _ in steps) < 12, steps


def test_layers_of_ter(tmp_path):
    """The base map cooked from the helper's .ter has the same pixels as the helper's own."""
    lupa = pytest.importorskip("lupa.luajit21")
    root = str(tmp_path)
    tp.make_level(root)
    w = th.Windows(th.LevelFiles(root))
    w.W = 1024
    ter, layers = w.ter(1536, 1280)
    (tmp_path / "w.ter").write_bytes(ter)
    lua = lupa.LuaRuntime(encoding=None)
    lua.execute(b"package.path = '" + os.path.join(HERE, "../mod/lua/ge/extensions/?.lua").encode() + b";' .. package.path")
    f = lua.eval(b"""function(ter, dir, mats, keys, flat)
      local t = require('ticino/terwin')
      local cfg = { window = 1024, basePx = 4, block = 1280, materials = { 'Grass', 'Asphalt', 'Concrete', 'Rock' },
        baseTextures = { 't_nat', 't_rock' }, baseFlat = { Grass = { 0, 90, 60 }, Asphalt = { 40, 90, 60 }, Concrete = { 80, 90, 60 }, Rock = { 120, 90, 60 } } }
      return table.concat(t.combinedRows(t.newCache(dir, 99), cfg, { Grass = 't_nat', Rock = 't_rock' }, t.terLayers(ter, cfg), 1536, 1280, function() end))
    end""")
    got = f(str(tmp_path / "w.ter").encode(), (root + "/levels/ticino/blocks/base/").encode())
    assert got == w.base_rgb(1536, 1280, layers).tobytes()


def test_old_cache_files(tmp_path):
    """The cache files of left windows stay (the game may still hold the first), but never more than OLD_CACHE_MAX."""
    pytest.importorskip("lupa")
    tp.make_level(str(tmp_path))
    s = {"helper": False, "stream": {"OLD_FILES_MS": 1000, "OLD_CACHE_MAX": 1}, "level": {"window": 512}}
    r = tp.run(str(tmp_path), s, {"PROF": os.path.join(HERE, "cache_probe.lua")}, 60)
    assert r.returncode == 0, r.stderr[-1500:]
    moves, left = map(int, re.search(r"cache probe: (\d+) moves.* (\d+) left", r.stdout).groups())
    assert moves >= 6 and left <= 4, (moves, left)          # now, before, one kept, one being made
