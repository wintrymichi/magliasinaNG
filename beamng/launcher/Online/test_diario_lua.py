"""Tests of the driver's diary (magliasinaDiario.lua) in LuaJIT 2.1 with a made-up engine.
Run: python -m pip install lupa; python beamng/launcher/Online/test_diario_lua.py (launcher.yml runs it)."""
import os
import sys
from lupa import luajit21 as L

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'magliasinaDiario.lua'), encoding='utf-8').read()

HARNESS = r'''
files, unix, toasts, shots = {}, 1000000, 0, {}
pos = {x = 0, y = 0, z = 300}
info = {spawnPoints = {{objectname = "spawn_pura", translationId = "Pura"}, {objectname = "spawn_agno", translationId = "Agno"}, {objectname = "spawn_gone"}}}
os.time = function() return unix end
os.date = function(f) return f == "%Y-%m-%d" and "2026-12-23" or "20261223_1900" .. string.format("%02d", unix % 60) end
beamng_versiond = "0.41.0.0"
function log() end
function jsonReadFile(p) if p:find("info.json") then return info end return files[p] end
function jsonWriteFile(p, d) files[p] = d end
FS = {fileExists = function(_, p) return files[p] ~= nil end, removeFile = function(_, p) files[p] = nil end,
  directoryExists = function() return false end, directoryCreate = function() end}
package.preload["screenshot"] = function() return {createScreenshotTracked = function(o) shots[#shots + 1] = o.filename end} end
guihooks = {trigger = function() toasts = toasts + 1 end}
local at = {spawn_pura = {x = 0, y = 100, z = 0}, spawn_agno = {x = 5000, y = 0, z = 0}}
scenetree = {findObject = function(n) if not at[n] then return nil end return {getPosition = function() return at[n] end} end}
be = {getPlayerVehicle = function() if not pos then return nil end return {getPosition = function() return pos end} end}
core_camera = {getPosition = function() return {x = 1, y = 2, z = 3} end, getQuat = function() return {x = 0, y = 0, z = 0, w = 1} end}
S = "/settings/magliasina/"
function drive(seconds, ms, sim)
  for _ = 1, seconds * 20 do
    if pos then pos = {x = pos.x + ms * 0.05, y = pos.y, z = pos.z} end
    ext.onUpdate(0.05, sim or 0.05)
  end
end
'''

bad = []


def check(ok, what):
    if not ok:
        bad.append(what)


def game():
    lua = L.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(HARNESS)
    lua.globals().ext = lua.execute(src)
    return lua


# another map: no file at all
g = game()
g.execute('ext.onClientPreStartMission("/levels/italy/main.level.json"); ext.onWorldReadyState(2); drive(100, 20); ext.onExit()')
check(g.eval('next(files) == nil'), 'files on another map')

# 100 s at 20 m/s, 50 s paused, a reset 4 km away, 10 s standing
g = game()
g.execute('ext.onClientPreStartMission("/levels/magliaso_pura/main.level.json"); drive(5, 0); ext.onWorldReadyState(2); drive(11, 20)')
s = g.eval('files[S .. "stato.json"]')
check(s and s['driving'] is True and s['place'] == 'spawn_pura' and s['name'] == 'Pura', 'state %s' % (s and dict(s)))
g.execute('drive(89, 20); drive(50, 0, 0); pos = {x = 5000, y = 0, z = 300}; drive(20, 0)')
s = g.eval('files[S .. "stato.json"]')
check(s['name'] == 'Agno' and s['metres'] < 50, 'place after the jump')
g.execute('ext.onClientEndMission("x")')
m = g.eval('files[S .. "statistiche.json"].levels.magliaso_pura')
check(abs(m['seconds'] - 120) < 1.5, 'seconds %s' % m['seconds'])
check(abs(m['metres'] - 2000) < 40, 'metres %s' % m['metres'])
check(70 <= m['top_kmh'] <= 74, 'top speed %s' % m['top_kmh'])
check(abs(g.eval('files[S .. "statistiche.json"].days["2026-12-23"].seconds') - 120) < 1.5, 'day')
check(g.eval('files[S .. "stato.json"].driving') is False, 'still driving after the end')

# a second drive adds to the file
g.execute('ext.onClientPreStartMission("/levels/magliaso_pura/main.level.json"); ext.onWorldReadyState(2); drive(30, 10); ext.onExit()')
check(abs(g.eval('files[S .. "statistiche.json"].levels.magliaso_pura.seconds') - 150) < 2, 'second drive')

# a defect: marked once, the message after the picture; an old request is only removed
g = game()
g.execute('ext.onClientPreStartMission("/levels/magliaso_pura/main.level.json"); ext.onWorldReadyState(2); drive(1, 0)')
g.execute('files[S .. "difetto_richiesta.json"] = {at = unix, text = "ok"}; drive(1, 0)')
check(g.eval('#files[S .. "difetti.json"].marks') == 1 and g.eval('toasts') == 0 and g.eval('#shots') == 1, 'mark')
g.execute('drive(3, 0)')
check(g.eval('toasts') == 1 and g.eval('#files[S .. "difetti.json"].marks') == 1, 'mark twice or no message')
k = g.eval('files[S .. "difetti.json"].marks[1]')
check(k['car']['z'] == 300 and k['camera']['y'] == 2 and k['name'] == 'Pura' and k['picture'] == k['id'] + '.jpg', 'mark data')
g.execute('files[S .. "difetto_richiesta.json"] = {at = unix - 100}; drive(1, 0)')
check(g.eval('#files[S .. "difetti.json"].marks') == 1 and g.eval('files[S .. "difetto_richiesta.json"] == nil'), 'old request')
g.execute('for k = 1, 60 do unix = unix + 1; files[S .. "difetto_richiesta.json"] = {at = unix}; drive(1, 0) end')
check(g.eval('#files[S .. "difetti.json"].marks') == 50, 'marks kept')

# BeamNG's Discord status: aside while the launcher says it shows its own, back when it stops, at the end, never elsewhere
DISCORD = '''
enabled, cleared, on = true, 0, {richPresence = true, richPresenceDiscord = true}
Discord = {setEnabled = function(v) enabled = v end, clearActivity = function() cleared = cleared + 1 end}
settings = {getValue = function(k) return on[k] end}
util_richPresence = {richPresenceEnabled = true}
files[S .. "discord.json"] = {at = unix}
'''
g = game()
g.execute(DISCORD + 'ext.onClientPreStartMission("/levels/magliaso_pura/main.level.json")')
s = g.eval('files[S .. "stato.json"]')
check(s['loading'] is True and s['driving'] is False and s['level'] == 'magliaso_pura', 'state while loading')
check(g.eval('enabled') is False and g.eval('cleared') == 1, "BeamNG's status while loading")
g.execute('ext.onWorldReadyState(2); drive(20, 10)')
check(g.eval('enabled') is False and g.eval('cleared') == 1 and g.eval('files[S .. "stato.json"].loading') is None, "BeamNG's status while driving")
g.execute('unix = unix + 60; drive(6, 10)')
check(g.eval('enabled') is True, "BeamNG's status after the launcher was closed")
g.execute('files[S .. "discord.json"] = {at = unix}; drive(6, 10)')
check(g.eval('enabled') is False, "the launcher's status again")
g.execute('ext.onClientEndMission("x")')
check(g.eval('enabled') is True, "BeamNG's status after our level")
g.execute('ext.onClientPreStartMission("/levels/italy/main.level.json"); drive(20, 10)')
check(g.eval('enabled') is True and g.eval('cleared') == 2, "BeamNG's status on another map")
g = game()
g.execute(DISCORD + 'on.richPresenceDiscord = false; enabled = false; ext.onClientPreStartMission("/levels/ticino/main.level.json"); ext.onExit()')
check(g.eval('enabled') is False, "turned on for a player who has it off")

# no car, no engine functions: no error
g = game()
g.execute('pos = nil; core_camera = nil; FS = nil; scenetree = nil; guihooks = nil; '
          'ext.onClientPreStartMission("/levels/ticino/main.level.json"); ext.onWorldReadyState(2); drive(100, 0); ext.onExit()')
check(g.eval('files[S .. "stato.json"].level') == 'ticino', 'old engine')

for b in bad:
    print('FAIL:', b)
print('diary lua test:', 'FAILED' if bad else 'ok')
sys.exit(1 if bad else 0)
