"""Tests of the in-game piece of «Gioca online» (magliasinaOnline.lua) in LuaJIT 2.1 (the game's Lua) with made-up
BeamMP extensions: one join per request, guest login only after BeamMP's terms, old or bad requests ignored, BeamMP's
menu opened (and seen mounted) before the join, the terms left to the player.
Run: python -m pip install lupa; python beamng/launcher/Online/test_online_lua.py (launcher.yml runs it)."""
import sys, json, time
from lupa import luajit21 as L
import os
src = open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'magliasinaOnline.lua'), encoding='utf-8').read()

HARNESS = r'''
files = {}
calls = {}
toasts = {}
function note(k, v) calls[#calls+1] = k .. (v and (' ' .. v) or '') end
FS = {
  fileExists = function(self, p) return files[p] ~= nil end,
  removeFile = function(self, p) files[p] = nil; note('remove', p) end,
}
function jsonReadFile(p) return files[p] end
guihooks = { trigger = function(n, d)
  if n == 'toastrMsg' then toasts[#toasts+1] = d.msg else note('hook', n .. ' ' .. tostring(d and d.state)) end
end }
messages = {}
function ui_message(msg, secs, cat, icon) messages[#messages+1] = msg end
function log(l, t, m) note('log', m) end
-- the game's UI: BeamMP's routes exist only once its ui-vue mod registered them (uiRoutes); navigating there mounts
-- BeamMPMain.vue, which asks MPConfig.getFavorites() once per mount
uiRoutes = true
menuMounted = false
function mountMenu() if not menuMounted then menuMounted = true; MPConfig.getFavorites() end end
extensions = { ui_router = { navigate = function(r)
  note('navigate', r)
  if r:sub(1, 11) ~= 'menu.beammp' then menuMounted = false; return end
  if not uiRoutes then note('log', 'Route not found: ' .. r); return end
  mountMenu()
end } }
now = 1000000
os.time = function() return now end
auth = nil
tos = true
launcherUp = false
mp = false
MPCoreNetwork = {
  isLauncherConnected = function() return launcherUp end,
  getAuthResult = function() return auth or {} end,
  autoLogin = function() note('autoLogin') end,
  login = function(x) note('login', x and 'ARGS' or 'guest') end,
  connectToServer = function(h, p, n, s)
    note('connect', h .. ':' .. p .. ' ' .. tostring(n) .. ' skip=' .. tostring(s) .. ' menu=' .. tostring(menuMounted) .. ' tos=' .. tostring(tos))
  end,
  isMPSession = function() return mp end,
  isGoingMPSession = function() return false end,
}
favourites = 0
function newMPConfig() return { getConfig = function() return { tos = tos } end,
                                getFavorites = function() favourites = favourites + 1; return {} end } end
MPConfig = newMPConfig()
origFav = MPConfig.getFavorites
function run(m, secs) for i = 1, secs * 10 do m.onUpdate(0.1) end end
function has(prefix) for _, c in ipairs(calls) do if c:sub(1, #prefix) == prefix then return true end end return false end
function count(prefix) local n = 0 for _, c in ipairs(calls) do if c:sub(1, #prefix) == prefix then n = n + 1 end end return n end
function reset()
  calls = {}; toasts = {}; messages = {}; auth = nil; tos = true; launcherUp = false; mp = false
  uiRoutes = true; menuMounted = false; favourites = 0; MPConfig = newMPConfig(); origFav = MPConfig.getFavorites
end
function toasted(word) for _, t in ipairs(toasts) do if t:find(word, 1, true) then return true end end return false end
function load_ext() return loadstring(SRC)() end
REQ = '/settings/magliasina/online_request.json'
function request(age, extra)
  local r = { version = 1, host = 'server.wintrymichi.ch', port = 30814, name = 'Wintry BeamMP Server', guest = true, lang = 'it', created = now - age }
  for k, v in pairs(extra or {}) do r[k] = v end
  files[REQ] = r
end
'''
lua = L.LuaRuntime()
lua.globals().SRC = src
lua.execute(HARNESS)
bad = []
def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: bad.append(what)
g = lua.globals()

# 1. normal start: no request
lua.execute("reset(); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=1}; run(m, 30)")
check(not lua.eval("has('connect')") and not lua.eval("has('navigate')") and lua.eval("#toasts") == 0, "no request: nothing happens")

# 2. fresh request, logged in account
lua.execute("reset(); request(30); m = load_ext(); m.onExtensionLoaded()")
check(lua.eval("files[REQ] == nil"), "request removed at once")
lua.execute("run(m, 5)")
check(not lua.eval("has('connect')"), "waits for the BeamMP Launcher")
lua.execute("launcherUp = true; run(m, 3)")
check(not lua.eval("has('connect')"), "waits for the login answer")
lua.execute("auth = {Auth=1, username='michi'}; run(m, 5)")
check(lua.eval("count('connect')") == 1 and lua.eval("has('connect server.wintrymichi.ch:30814 Wintry BeamMP Server skip=false menu=true tos=true')"), "joins once, security prompt kept, BeamMP menu mounted")
check(lua.eval("favourites") == 1 and lua.eval("MPConfig.getFavorites == origFav"), "the menu's favourites call went through, the probe is removed after the join")
check(lua.eval("#messages") == lua.eval("#toasts") and lua.eval("has('log message to the player')"), "every toast also goes to ui_message and the log")
check(lua.eval("has('navigate menu.beammp')"), "BeamMP menu opened")
check(not lua.eval("has('login')"), "no guest login when logged in")
lua.execute("run(m, 60)")
check(lua.eval("count('connect')") == 1, "still one join")
# a second extension load (Lua reload / next start): nothing
lua.execute("m2 = load_ext(); m2.onExtensionLoaded(); run(m2, 30)")
check(lua.eval("count('connect')") == 1, "next start does not join again")

# 3. guest
lua.execute("reset(); request(5); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=0, role='USER'}; run(m, 3)")
check(lua.eval("count('login guest')") == 1 and not lua.eval("has('connect')"), "guest login once, not joined yet")
lua.execute("run(m, 5)")
check(lua.eval("count('login')") == 1, "guest login not repeated")
lua.execute("auth = {success=true, username='guest123'}; run(m, 3)")
check(lua.eval("count('connect')") == 1, "joins after the guest login")

# 4. terms not accepted: no guest login, waits for the player
lua.execute("reset(); tos = false; request(5); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=0}; run(m, 30)")
check(not lua.eval("has('login')") and not lua.eval("has('connect')") and lua.eval("#toasts") >= 2, "terms not accepted: no guest login, a message")
lua.execute("auth = {success=true}; run(m, 10)")
check(not lua.eval("has('connect')"), "logged in by hand but terms still not accepted: waits")
lua.execute("tos = true; run(m, 3)")
check(lua.eval("count('connect')") == 1, "joins once the player accepted the terms and logged in")

# 5. guest not allowed by the request
lua.execute("reset(); request(5, {guest=false}); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=0}; run(m, 10)")
check(not lua.eval("has('login')") and not lua.eval("has('connect')"), "guest off: waits for the player's own login")

# 6. stale and bad requests
for age, extra, what in [(21*60, None, "old request"), (5, "{host='evil host;'}", "bad host"), (5, "{port=0}", "bad port"), (5, "{version=2}", "other format"), (-3600, None, "request from the future")]:
    lua.execute("reset(); request(%d, %s); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=1}; run(m, 10)" % (age, extra or 'nil'))
    check(lua.eval("files[REQ] == nil") and not lua.eval("has('connect')"), what + ": removed, ignored")

# 7. give up
lua.execute("reset(); request(5); m = load_ext(); m.onExtensionLoaded(); run(m, 601)")
check(not lua.eval("has('connect')") and lua.eval("m.state()") == 'done', "gives up after 10 min without the BeamMP Launcher")

# 8. Lua reload in the middle keeps the request
lua.execute("reset(); request(5); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; run(m, 2); d = m.onSerialize(); m = load_ext(); m.onExtensionLoaded(); m.onDeserialized(d); auth = {Auth=1}; run(m, 3)")
check(lua.eval("count('connect')") == 1, "a Lua reload before the join keeps the request")

# 9. already in a session
lua.execute("reset(); request(5); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=1}; mp = true; run(m, 5)")
check(not lua.eval("has('connect')"), "already in a session: no join")

# 10. MPCoreNetwork missing at first
lua.execute("reset(); saved = MPCoreNetwork; MPCoreNetwork = nil; request(5); m = load_ext(); m.onExtensionLoaded(); run(m, 5); MPCoreNetwork = saved; launcherUp = true; auth = {Auth=1}; run(m, 5)")
check(lua.eval("count('connect')") == 1, "waits for BeamMP's extensions to load")

# 11. the real first test: BeamMP's routes not registered yet when the BeamMP Launcher connects («Route not found»),
#     account logged in, terms NOT accepted
lua.execute("reset(); tos = false; uiRoutes = false; request(5); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=1}; run(m, 9)")
check(lua.eval("has('log Route not found: menu.beammp')") and lua.eval("count('navigate')") >= 2 and not lua.eval("has('connect')"), "route not there yet: tries again, no join")
check(lua.eval("has('log open BeamMP menu, try 2: ui_router.navigate menu.beammp.launcher')"), "each try logged with its route")
lua.execute("uiRoutes = true; run(m, 5)")
check(lua.eval("menuMounted") and lua.eval("m.state()") == 'auth' and not lua.eval("has('connect')"), "menu opened once the routes exist")
lua.execute("run(m, 60)")
check(not lua.eval("has('connect')") and lua.eval("toasted('Accetta i termini di BeamMP')"), "logged in but terms not accepted: no join, the player is told")
check(not lua.eval("has('login')"), "terms not accepted: no login on the player's behalf")
lua.execute("tos = true; run(m, 3)")
check(lua.eval("count('connect')") == 1 and lua.eval("has('connect server.wintrymichi.ch:30814 Wintry BeamMP Server skip=false menu=true tos=true')"), "joins once the player accepted the terms")

# 12. the routes never come: a capped number of tries, then the player is asked to open the menu by hand
lua.execute("reset(); uiRoutes = false; request(5); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=1}; run(m, 120)")
check(lua.eval("count('navigate')") == 8 and not lua.eval("has('connect')"), "8 tries to open the menu, no join without it")
check(lua.eval("toasted('Altro… → BeamMP')"), "asks to open BeamMP's menu by hand")
lua.execute("mountMenu(); run(m, 3)")
check(lua.eval("count('connect')") == 1, "joins once the player opened the menu by hand")

# 13. the menu was already mounted before the BeamMP Launcher connected: still opened once, then the join
lua.execute("reset(); request(5); m = load_ext(); m.onExtensionLoaded(); run(m, 2); mountMenu(); run(m, 2); launcherUp = true; auth = {Auth=1}; run(m, 5)")
check(lua.eval("count('navigate')") == 1 and lua.eval("count('connect')") == 1, "menu seen early: one navigation, one join")

# 14. a BeamMP without MPConfig.getFavorites: cannot see the menu, goes on after a few seconds
lua.execute("reset(); MPConfig.getFavorites = nil; request(5); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=1}; run(m, 10)")
check(lua.eval("count('connect')") == 1 and lua.eval("has('log cannot tell whether BeamMP menu is open')"), "no favourites function: joins after the menu tries")

# 15. no ui_router (older UI): ChangeState
lua.execute("reset(); saved_r = extensions.ui_router; extensions.ui_router = nil; request(5); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; auth = {Auth=1}; run(m, 3)")
check(lua.eval("has('hook ChangeState menu.beammp')"), "no ui_router: ChangeState fallback")
lua.execute("extensions.ui_router = saved_r")

# 16. giving up restores BeamMP's function
lua.execute("reset(); uiRoutes = false; request(5); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; run(m, 601)")
check(lua.eval("m.state()") == 'done' and lua.eval("MPConfig.getFavorites == origFav") and lua.eval("toasted('Direct Connect')"), "gives up: probe removed, address given")

print("FAILURES:", len(bad))
sys.exit(1 if bad else 0)
