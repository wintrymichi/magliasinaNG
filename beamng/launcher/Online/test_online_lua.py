"""Tests of the in-game piece of «Gioca online» (magliasinaOnline.lua) in LuaJIT 2.1 (the game's Lua) with made-up
BeamMP extensions, a made-up BeamMP Launcher and a made-up UI page. What the model holds, from the two tests in the game
(2026-12-22) and the BeamMP sources (docs/lezioni/launcher.md):
  * BeamMP's routes exist only once its ui-vue mod registered them («Route not found» before);
  * the game moves to its own main menu once at start: a BeamMP menu opened before that is closed again;
  * mounting BeamMP's menu (BeamMPMain.vue onMounted) asks for the server list when logged in, and a server list
    request ('B') makes the BeamMP Launcher close a connection still being set up (NetReset); after 'L' (isMPSession)
    BeamMP's Lua no longer sends 'B';
  * with skipModWarning the join runs in Lua without any UI ('W' answered 'WY'), the loading text goes through
    UI.updateLoading, BeamMP hooks onBeamMPPostJoin once the map is loaded and onBeamMPServerLeave when it leaves.
Run: python -m pip install lupa; python beamng/launcher/Online/test_online_lua.py [file.lua] (launcher.yml runs it)."""
import sys, os
from lupa import luajit21 as L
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
now = 1000000
os.time = function() return now end

-- ------------------------------------------------------------------ the UI page
-- uiUp: the page runs JS; uiRoutes: BeamMP's routes are registered; route: what is on screen; homeAt: the moment the
-- game moves to its own main menu (once); listeners: BeamMPMain.vue was mounted once (its UI events are listened to)
function mountMenu()
  if route == 'menu.beammp' then return end
  route = 'menu.beammp'; listeners = true; mounts = mounts + 1
  MPConfig.getFavorites()
  if loggedIn then MPCoreNetwork.requestServerList() end   -- BeamMPMain.vue onMounted, through the table like the UI
end
function goHome() route = 'menu.mainmenu' end
extensions = { ui_router = { navigate = function(r)
  note('navigate', r)
  if r:sub(1, 11) ~= 'menu.beammp' then route = r; return end
  if not uiRoutes then note('log', 'Route not found: ' .. r); return end
  mountMenu()
end } }
answers = {}
be = { executeJS = function(self, js)
  note('js')
  if not uiUp then return end
  if not js:find(".beammp-route", 1, true) or not js:find('bngApi.engineLua', 1, true) then note('badjs'); return end
  answers[#answers+1] = true                                 -- answered in a later frame, like bngApi.engineLua
end }

-- ------------------------------------------------------------------ BeamMP (MPCoreNetwork, MPConfig, UI) and its Launcher
function newBeamMP()
  MPCoreNetwork = {
    isLauncherConnected = function() return launcherUp end,
    getAuthResult = function() return auth or {} end,
    autoLogin = function() note('autoLogin') end,
    login = function(x) note('login', x and 'ARGS' or 'guest') end,
    connectToServer = function(h, p, n, s)
      note('connect', h .. ':' .. p .. ' ' .. tostring(n) .. ' skip=' .. tostring(s) .. ' menu=' .. tostring(route == 'menu.beammp') .. ' tos=' .. tostring(tos))
      pending, pendingAt, pendingSkip, approved = true, T, s == true, false
      if not pendingSkip then promptSeen = listeners end
    end,
    requestServerList = function()
      note('B')
      if pending and not mp then pending = false; note('killed') end   -- BeamMP-Launcher Core.cpp case 'B': NetReset()
    end,
    sendBeamMPInfo = function() note('cachedList') end,
    leaveServer = function()
      note('leave'); pending = false; mp = false; loadingAt = nil
      hook('onBeamMPServerLeave')
    end,
    isMPSession = function() return mp end,
    isGoingMPSession = function() return mp and not joined end,
  }
  MPConfig = { getConfig = function() return { tos = tos } end,
               getFavorites = function() favourites = favourites + 1; return {} end }
  UI = { updateLoading = function(d) note('loading', d) end }
  origList, origLoad = MPCoreNetwork.requestServerList, UI.updateLoading
end
function hook(name) if magliasinaOnline and magliasinaOnline[name] then magliasinaOnline[name]() end end

LOADING = { 'lLoading...', 'lDownloading Resource 1/2: magliaso_pura_v3.4.zip (12.5%) at 80.0 Mbit/s',
            'lDownloading Resource 1/2: magliaso_pura_v3.4.zip (99.9%) at 80.0 Mbit/s',
            'lLoading Resource 2/2: magliaso_pura_v3.4_skin.zip', 'ldone' }
function simLauncher()
  if pending and not mp and not launcherDead and T - pendingAt >= serverDelay and (pendingSkip or approved) then
    mp = true; loadingAt = T; note('L')                       -- the server's mod list: BeamMP's session starts
  end
  if mp and loadingAt and not joined then
    local i = math.floor((T - loadingAt) / 2) + 1
    if i <= #LOADING and i > loadingStep then loadingStep = i; UI.updateLoading(LOADING[i]) end
    if T - loadingAt >= 2 * #LOADING + mapTime then joined = true; note('joined'); hook('onBeamMPPostJoin') end
  end
end

function run(m, secs)
  for i = 1, secs * 10 do
    T = T + 0.1
    if homeAt and T >= homeAt then homeAt = nil; goHome(); note('game main menu') end
    local a = answers; answers = {}
    for _ in ipairs(a) do magliasinaOnline.uiProbe(route == 'menu.beammp', tosLocal) end
    m.onUpdate(0.1)
    simLauncher()
  end
end
function has(prefix) for _, c in ipairs(calls) do if c:sub(1, #prefix) == prefix then return true end end return false end
function count(prefix) local n = 0 for _, c in ipairs(calls) do if c:sub(1, #prefix) == prefix then n = n + 1 end end return n end
function toasted(word) for _, t in ipairs(toasts) do if t:find(word, 1, true) then return true end end return false end
function reset()
  calls = {}; toasts = {}; messages = {}; answers = {}; T = 0
  auth = nil; tos = true; tosLocal = false; launcherUp = false; mp = false; joined = false; loggedIn = false
  uiUp = true; uiRoutes = true; route = 'startup'; homeAt = nil; listeners = false; mounts = 0; favourites = 0
  pending = false; pendingAt = 0; pendingSkip = false; approved = false; promptSeen = false
  launcherDead = false; serverDelay = 2; mapTime = 10; loadingAt = nil; loadingStep = 0
  newBeamMP()
end
function load_ext() magliasinaOnline = loadstring(SRC)(); return magliasinaOnline end
function login(a) auth = a; loggedIn = a and (a.Auth == 1 or a.success == true) or false end
REQ = '/settings/magliasina/online_request.json'
function request(age, extra)
  local r = { version = 1, host = 'server.wintrymichi.ch', port = 30814, name = 'Wintry BeamMP Server', guest = true, lang = 'it', created = now - age }
  for k, v in pairs(extra or {}) do r[k] = v end
  files[REQ] = r
end
function start(extra) request(5, extra); m = load_ext(); m.onExtensionLoaded() end
'''
lua = L.LuaRuntime()
lua.globals().SRC = src
lua.execute(HARNESS)
bad = []
def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: bad.append(what)
E = lua.eval
X = lua.execute

# 1. normal start: no request
X("reset(); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; login({Auth=1}); run(m, 30)")
check(not E("has('connect')") and not E("has('navigate')") and not E("has('js')") and E("#toasts") == 0, "no request: nothing happens")

# 2. THE NEW PLAYER CASE: game closed, one click, terms accepted, account logged in, same version; the menu is never
#    opened and the game moves to its own main menu at start
X("reset(); homeAt = 8; start()")
check(E("files[REQ] == nil"), "request removed at once")
X("run(m, 5)")
check(not E("has('connect')"), "waits for the BeamMP Launcher")
X("launcherUp = true; run(m, 3)")
check(not E("has('connect')"), "waits for the login answer")
X("login({Auth=1, username='michi'}); run(m, 5)")
check(E("count('connect')") == 1 and E("has('connect server.wintrymichi.ch:30814 Wintry BeamMP Server skip=true menu=false tos=true')"),
      "joins once, our server: BeamMP's mod prompt skipped, no menu needed")
check(not E("has('navigate')") and not E("has('hook ChangeState')"), "BeamMP's menu is never opened")
check(E("toasted('Ciao') or toasted('Entro nel server')") and E("toasted('Collegamento a server.wintrymichi.ch:30814')"), "greeting and connecting toasts")
X("run(m, 40)")
check(E("has('L')") and E("has('joined')") and E("m.state()") == 'done', "the join goes on in Lua to the map: on the server")
check(E("toasted('Scarico le mod del server (1/2): magliaso_pura_v3.4.zip 12 %')") and E("toasted('Preparo le mod del server')")
      and E("toasted('carico la mappa')") and E("toasted('Sei nel server')"), "progress shown: download, mods, map, joined")
check(E("count('loading')") == 5, "BeamMP's own loading handler still gets every text")
check(E("MPCoreNetwork.requestServerList == origList") and E("UI.updateLoading == origLoad"), "BeamMP's functions put back")
check(E("#messages") == E("#toasts") and E("has('log message to the player')"), "every toast also goes to ui_message and the log")
check(not E("has('login')"), "no guest login when logged in")
X("m2 = load_ext(); m2.onExtensionLoaded(); run(m2, 30)")
check(E("count('connect')") == 1, "next start does not join again")

# 3. the version-mismatch case of the second test: the player opens BeamMP's menu while the join is being set up.
#    BeamMPMain.vue asks for the server list; the BeamMP Launcher would close the pending connection ('B')
X("reset(); serverDelay = 6; start(); launcherUp = true; login({Auth=1}); run(m, 5)")
check(E("count('connect')") == 1 and not E("has('L')"), "joining, the server has not answered yet")
X("mountMenu(); run(m, 1)")
check(E("mounts") == 1 and not E("has('killed')") and not E("has('B')") and E("has('cachedList')")
      and E("has('log BeamMP server list request held back')"), "menu opened during the join: server list request held back, connection kept")
X("run(m, 40)")
check(E("has('joined')") and E("count('connect')") == 1, "and the join ends on the server")
X("reset(); start(); launcherUp = true; login({Auth=1}); run(m, 30); mountMenu()")
check(E("has('B')") and not E("has('killed')"), "after the join the menu's server list goes to BeamMP as usual")

# 4. the old file (573c283) on the case of 3: the BeamMP Launcher closes the connection, no message to the player
#    (this is what the test in the game showed; checked when the old file is given: test_online_lua.py old.lua)

# 5. guest
X("reset(); start(); launcherUp = true; login({Auth=0, role='USER'}); run(m, 3)")
check(E("count('login guest')") == 1 and not E("has('connect')"), "guest login once, not joined yet")
X("run(m, 5)")
check(E("count('login')") == 1, "guest login not repeated")
X("login({success=true, username='guest123'}); run(m, 3)")
check(E("count('connect')") == 1 and not E("has('navigate')"), "joins after the guest login, no menu")

# 6. terms not accepted, BeamMP's routes registered late, and the game moving to its main menu just after our first
#    successful open (the second test: «Route not found» twice, menu seen once, then the main menu again)
X("reset(); tos = false; uiRoutes = false; start(); launcherUp = true; login({Auth=1}); run(m, 7)")
check(E("has('log Route not found: menu.beammp')") and E("count('navigate')") >= 2 and not E("has('connect')"), "route not there yet: tries again, no join")
check(E("has('log open BeamMP menu, try 2: ui_router.navigate menu.beammp.launcher')"), "each try logged with its route")
X("uiRoutes = true; run(m, 3.1); homeAt = T + 1; run(m, 1.5)")
check(E("route") == 'menu.mainmenu' and E("m.state()") == 'menu', "menu seen once, then the game's main menu: not taken as open")
X("run(m, 8)")
check(E("route") == 'menu.beammp' and E("m.state()") == 'auth' and E("mounts") >= 2, "opened again: on screen and it stays")
n_nav = E("count('navigate')")
X("run(m, 60)")
check(E("count('navigate')") == n_nav, "no more navigation once the menu stays")
check(not E("has('connect')") and E("toasted('Accetta i termini di BeamMP')"), "terms not accepted: no join, the player is told")
check(not E("has('login')"), "terms not accepted: no login on the player's behalf")
X("tos = true; run(m, 3)")
check(E("count('connect')") == 1 and E("has('connect server.wintrymichi.ch:30814 Wintry BeamMP Server skip=true menu=true tos=true')"), "joins once the player accepted the terms")
X("run(m, 40)")
check(E("has('joined')") and not E("has('killed')"), "on the server")

# 6b. the game's move to its main menu comes late (after the menu was seen staying): opened again, not by the player
X("reset(); tos = false; start(); launcherUp = true; login({Auth=1}); run(m, 8)")
check(E("m.state()") == 'auth' and E("route") == 'menu.beammp', "menu on screen and staying")
X("goHome(); run(m, 8)")
check(E("route") == 'menu.beammp' and E("has('log BeamMP menu closed again')"), "closed a few seconds later: opened again")
X("run(m, 15); goHome(); run(m, 20)")
check(E("route") == 'menu.mainmenu' and E("toasted('Accetta i termini di BeamMP')"), "closed long after (the player): left closed, the player is told")
X("tos = true; run(m, 3)")
check(E("count('connect')") == 1, "joins once the terms are accepted")

# 7. terms accepted only in the UI's localStorage (config.tos false): no menu needed
X("reset(); tos = false; tosLocal = true; start(); launcherUp = true; login({Auth=1}); run(m, 8)")
check(E("count('connect')") == 1 and not E("has('navigate')"), "localStorage acceptance counts: joins without the menu")

# 8. terms not accepted and the routes never come: capped tries, then the player opens the menu by hand
X("reset(); tos = false; uiRoutes = false; start(); launcherUp = true; login({Auth=1}); run(m, 120)")
check(E("count('navigate')") == 12 and not E("has('connect')"), "12 tries to open the menu, no join without the terms")
check(E("toasted('Altro… → BeamMP')"), "asks to open BeamMP's menu by hand")
X("mountMenu(); run(m, 5); tos = true; run(m, 3)")
check(E("count('connect')") == 1, "joins once the player opened the menu by hand and accepted")

# 9. the UI page never answers our look (no be:executeJS): our server with the terms accepted still joins
X("reset(); uiUp = false; start(); launcherUp = true; login({Auth=1}); run(m, 10)")
check(not E("has('connect')"), "waits a little for the UI page")
X("run(m, 10)")
check(E("count('connect')") == 1, "then joins without it")
X("reset(); be_saved = be; be = nil; start(); launcherUp = true; login({Auth=1}); run(m, 20); be = be_saved")
check(E("count('connect')") == 1 and E("has('log cannot look at the UI')"), "no be at all: joins, logged once")

# 10. the BeamMP Launcher never starts the session: one more try, then the address
X("reset(); launcherDead = true; start(); launcherUp = true; login({Auth=1}); run(m, 50)")
check(E("count('connect')") == 2 and E("count('leave')") == 1 and E("toasted('riprovo')"), "no session after 45 s: leaves and tries once more")
check(not E("toasted('interrotto')"), "our own leave is not reported as a drop")
X("run(m, 50)")
check(E("count('connect')") == 2 and E("m.state()") == 'done' and E("toasted('Direct Connect')"), "second failure: gives the address")
check(E("MPCoreNetwork.requestServerList == origList") and E("UI.updateLoading == origLoad"), "BeamMP's functions put back after giving up")
X("reset(); launcherDead = true; start(); launcherUp = true; login({Auth=1}); run(m, 50); launcherDead = false; run(m, 40)")
check(E("has('joined')"), "the second try joins")

# 11. BeamMP leaves the server during the join (map not found, kicked...): a clear message
X("reset(); start(); launcherUp = true; login({Auth=1}); run(m, 8); MPCoreNetwork.leaveServer(); run(m, 2)")
check(E("toasted('interrotto')") and E("m.state()") == 'done', "BeamMP left the server: the player is told")

# 12. a message of BeamMP in the loading text (a refusal) reaches the player
X("reset(); LOADING_SAVED = LOADING; LOADING = {'lLoading...', 'lServer cannot find magliaso_pura_v3.4.zip'}; start(); launcherUp = true; login({Auth=1}); run(m, 15); LOADING = LOADING_SAVED")
check(E("toasted('BeamMP: Server cannot find magliaso_pura_v3.4.zip')"), "BeamMP's error text shown")

# 13. another server (not ours): the prompt is kept, so the menu must be on screen, and no retry while it waits
X("reset(); start({host='other.example.org'}); launcherUp = true; login({Auth=1}); run(m, 10)")
check(E("has('navigate menu.beammp')") and E("count('connect')") == 1 and E("has('connect other.example.org:30814 Wintry BeamMP Server skip=false menu=true')"),
      "another server: menu opened, BeamMP's mod prompt kept")
X("run(m, 100)")
check(E("count('connect')") == 1 and not E("has('leave')"), "waits for the player's answer to the prompt, no second try")
X("approved = true; run(m, 40)")
check(E("has('joined')"), "joins after the player's confirmation")

# 14. stale and bad requests
for age, extra, what in [(21*60, None, "old request"), (5, "{host='evil host;'}", "bad host"), (5, "{port=0}", "bad port"), (5, "{version=2}", "other format"), (-3600, None, "request from the future")]:
    X("reset(); request(%d, %s); m = load_ext(); m.onExtensionLoaded(); launcherUp = true; login({Auth=1}); run(m, 10)" % (age, extra or 'nil'))
    check(E("files[REQ] == nil") and not E("has('connect')"), what + ": removed, ignored")

# 15. give up without the BeamMP Launcher
X("reset(); start(); run(m, 601)")
check(not E("has('connect')") and E("m.state()") == 'done' and E("toasted('Direct Connect')"), "gives up after 10 min without the BeamMP Launcher")

# 16. a long download is not cut by the 10 minutes
X("reset(); mapTime = 900; start(); launcherUp = true; login({Auth=1}); run(m, 700)")
check(E("m.state()") == 'session' and not E("toasted('Non sono riuscito')"), "a long load is not given up after 10 min")
X("run(m, 300)")
check(E("has('joined')") and E("m.state()") == 'done', "and ends on the server")

# 17. Lua reload in the middle keeps the request
X("reset(); start(); launcherUp = true; run(m, 2); d = m.onSerialize(); m = load_ext(); m.onExtensionLoaded(); m.onDeserialized(d); login({Auth=1}); run(m, 3)")
check(E("count('connect')") == 1, "a Lua reload before the join keeps the request")
X("reset(); serverDelay = 6; start(); launcherUp = true; login({Auth=1}); run(m, 5); d = m.onSerialize(); m = load_ext(); m.onExtensionLoaded(); m.onDeserialized(d); run(m, 1); mountMenu(); run(m, 40)")
check(E("count('connect')") == 1 and not E("has('killed')") and E("has('joined')"), "a Lua reload while joining keeps the guard")

# 18. already in a session
X("reset(); start(); launcherUp = true; login({Auth=1}); mp = true; run(m, 5)")
check(not E("has('connect')"), "already in a session: no join")

# 19. MPCoreNetwork missing at first
X("reset(); saved = MPCoreNetwork; MPCoreNetwork = nil; start(); run(m, 5); MPCoreNetwork = saved; launcherUp = true; login({Auth=1}); run(m, 5)")
check(E("count('connect')") == 1, "waits for BeamMP's extensions to load")

# 20. no ui_router (older UI): ChangeState
X("reset(); tos = false; saved_r = extensions.ui_router; extensions.ui_router = nil; start(); launcherUp = true; login({Auth=1}); run(m, 3)")
check(E("has('hook ChangeState menu.beammp')"), "no ui_router: ChangeState fallback")
X("extensions.ui_router = saved_r")

# 21. unloaded while joining: BeamMP's functions put back
X("reset(); serverDelay = 6; start(); launcherUp = true; login({Auth=1}); run(m, 5); m.onExtensionUnloaded()")
check(E("MPCoreNetwork.requestServerList == origList") and E("UI.updateLoading == origLoad"), "unload puts BeamMP's functions back")

print("FAILURES:", len(bad))
sys.exit(1 if bad else 0)
