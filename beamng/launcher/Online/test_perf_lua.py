"""Tests of the performance measurement in the game (magliasinaPerf.lua) in LuaJIT 2.1 with a made-up engine.
Run: python -m pip install lupa; python beamng/launcher/Online/test_perf_lua.py (launcher.yml runs it).
With a folder as argument the last file written is left there as prestazioni.json (the launcher's own test reads it)."""
import json
import os
import sys
from lupa import luajit21 as L

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'magliasinaPerf.lua'), encoding='utf-8').read()

HARNESS = r'''
clock, unix, focus, written, stored = 0, 1000000, true, 0, nil
pos = {x = 120, y = -30}
os.clockhp = function() return clock end
os.time = function() return unix end
beamng_versiond = "0.41.0.0"
function log() end
function jsonReadFile() return stored end
function jsonWriteFile(p, d) written = written + 1; path = p; stored = d end
local G = 1024 * 1024 * 1024
regs = {["$fps::cpuTime"] = 9, ["$fps::gpuTime"] = 14}
VariableRegistry = {get = function(n, d) return regs[n] or d end}
settings = {getValue = function(k) return ({GraphicOverallQuality = "Ultra", GraphicDisplayResolutions = "2560 1440", fpsLimitEnabled = false})[k] end}
core_camera = {getPosition = function() return pos end}
core_modmanager = {getStats = function() return {zip = 4, unpacked = 1} end}
gameplay_traffic = {getTrafficAmount = function() return 6 end}
ram = 12
Engine = {
  isProgramFocused = function() return focus end,
  Platform = {
    getGPUInfo = function() return {name = "NVIDIA GeForce RTX 4070"} end,
    getGPUAdaptersInfo = function() return {{name = "Virtual Display", dedicatedVideoMemoryBytes = 0},
      {name = "NVIDIA GeForce RTX 4070", driverVersion = "32.0.15.8180", dedicatedVideoMemoryBytes = 12 * G, localUsageBytes = 7.2 * G}} end,
    getCPUInfo = function() return {name = "AMD Ryzen 7 7800X3D 8-Core Processor", coresPhysical = 8, coresLogical = 16} end,
    getMemoryInfo = function() return {osPhysAvailable = 31.2 * G, osPhysUsed = 20 * G, osVirtAvailable = 48 * G, processPhysUsed = ram * G, processVirtUsed = 18 * G} end,
    getOSInfo = function() return {type = "windows"} end,
    getPowerInfo = function() return {batteryPresent = false} end,
  },
  Render = {getAdapterType = function() return "Direct3D12" end, getMemoryInfo = function() return {valid = true, availableBytes = 4 * G} end},
}
function frames(n, ms, sim)
  for _ = 1, n do clock = clock + ms / 1000; ext.onUpdate(ms / 1000, sim or ms / 1000, ms / 1000) end
end
function session(k) return stored.sessions[k] end
'''


def game():
    lua = L.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(HARNESS)
    lua.globals().ext = lua.execute(src)
    return lua


def py(v):
    if L.lua_type(v) != 'table':
        return v
    keys = list(v.keys())
    if keys and all(isinstance(k, int) for k in keys):
        return [py(v[k]) for k in sorted(keys)]
    return {k: py(v[k]) for k in keys}


bad = []


def check(ok, what):
    if not ok:
        bad.append(what)


# another map: nothing measured, nothing written
g = game()
g.execute('ext.onClientPreStartMission("/levels/italy/main.level.json"); ext.onWorldReadyState(2); frames(5000, 16); ext.onExit()')
check(g.eval('written') == 0, 'measured on another map')

# loading: written at once, so that a crash while loading is seen
g = game()
g.execute('ext.onClientPreStartMission("/levels/magliaso_pura/main.level.json")')
s = py(g.eval('session(1)'))
check(s['phase'] == 'loading' and s['ended'] is False and 'drive' not in s, 'loading not written')
g.execute('clock = clock + 135; unix = unix + 135; ext.onWorldReadyState(1); ext.onWorldReadyState(2)')
s = py(g.eval('session(1)'))
check(s['phase'] == 'driving' and s['load_s'] == 135, 'loading time: %s' % s.get('load_s'))

# driving: 11 s that do not count, then 100 s at 10 ms with 20 frames of 120 ms, then a second square
g.execute('frames(1100, 10); frames(5000, 10); frames(20, 120); frames(5000, 10); pos = {x = 720, y = -30}; frames(100, 25)')
g.execute('focus = false; frames(200, 50); frames(100, 200); focus = true')      # in the background
g.execute('frames(100, 300, 0)')                                                   # paused
g.execute('ram = 21; frames(1000, 10); ext.onClientEndMission("x"); ext.onExit()')
s = py(g.eval('session(1)'))
d = s['drive']
check(s['ended'] is True, 'not ended')
check(d['over100'] == 20 and d['over50'] == 20 and d['over250'] == 0, 'hitches %s' % d)
check(d['max_ms'] == 120, 'max %s' % d['max_ms'])
check(abs(d['p50_ms'] - 10) < 0.6, 'p50 %s' % d['p50_ms'])
check(110 < d['seconds'] < 118, 'seconds %s' % d['seconds'])
check(sum(d['hist']) == d['frames'] and len(d['hist']) == 90, 'counts')
check(d['cpu_ms'] == 9 and d['gpu_ms'] == 14, 'cpu/gpu')
check(s['memory']['game_ram_gb'] == 21 and s['memory']['game_vram_gb'] == 7.2 and s['memory']['free_ram_gb'] == 11.2, 'memory %s' % s['memory'])
check(s['pc']['gpu'] == 'NVIDIA GeForce RTX 4070' and s['pc']['vram_gb'] == 12 and s['pc']['mods'] == 5, 'pc %s' % s['pc'])
check([(c['x'], c['y']) for c in s['cells']] == [(0, -1), (1, -1)] and s['cells'][0]['over100'] == 20, 'squares %s' % s['cells'])
check(g.eval('path') == '/settings/magliasina/prestazioni.json', 'path')

# a frame exactly on an edge and one over the last edge
g.execute('ext.onClientPreStartMission("/levels/ticino/main.level.json"); ext.onWorldReadyState(2); frames(1100, 10); '
          'frames(1, 25); frames(1, 25.5); frames(1, 3000); frames(50, 10); ext.onExit()')
s2 = py(g.eval('session(2)'))
check(s2['level'] == 'ticino' and s2['drive']['hist'][49] == 1 and s2['drive']['hist'][50] == 1 and s2['drive']['hist'][89] == 1, 'edges')
last = g.eval('stored')
if len(sys.argv) > 1:
    os.makedirs(sys.argv[1], exist_ok=True)
    with open(os.path.join(sys.argv[1], 'prestazioni.json'), 'w', encoding='utf-8') as f:
        json.dump(py(last), f)

# never more than 20 sessions
g.execute('for k = 1, 25 do ext.onClientPreStartMission("/levels/magliasina_cronoscalata/main.level.json") end')
check(g.eval('#stored.sessions') == 20, 'sessions kept')

# an engine without any of the functions: no error, gaps
g = game()
g.execute('Engine = {}; VariableRegistry = nil; settings = nil; core_camera = nil; core_modmanager = nil; gameplay_traffic = nil; '
          'ext.onClientPreStartMission("/levels/magliaso_pura/main.level.json"); ext.onWorldReadyState(2); frames(2500, 10); ext.onExit()')
check(py(g.eval('session(1)'))['drive']['frames'] > 1000, 'old engine')

for b in bad:
    print('FAIL:', b)
print('perf lua test:', 'FAILED' if bad else 'ok')
sys.exit(1 if bad else 0)
