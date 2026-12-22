-- MagliasinaNG launcher: «Gioca online» in one click (launcher 1.6, beamng/launcher/MainWindow.Online.cs).
--
-- The launcher writes this extension into <user>/mods/magliasina_online.zip and, for each click on «Gioca online», a
-- one-shot request <user>/settings/magliasina/online_request.json; then it starts the BeamMP Launcher, which starts the
-- game. Here, in the game:
--   * no request file (every normal game start): nothing happens;
--   * a request older than 20 minutes or not valid: removed, nothing happens;
--   * a fresh request: the file is removed at once (one join per click, also after a Lua reload), then we wait for
--     BeamMP's own extension MPCoreNetwork to be connected to the BeamMP Launcher and logged in, and call
--     MPCoreNetwork.connectToServer(host, port, name, skipModWarning), the function of BeamMP's own Direct Connect.
--
-- How (second test in the game, 2026-12-22, and the BeamMP sources; details in docs/lezioni/launcher.md):
--   * Our official server (server.wintrymichi.ch): skipModWarning = true. The launcher's panel already showed the
--     server and its map, and the player pressed «Gioca online» for it. With the prompt skipped, BeamMP's Lua answers
--     the BeamMP Launcher's 'W' itself (MPCoreNetwork handleModWarning sends 'WY') and the download, the server mods and
--     the map load run in Lua (packets 'L', 'U', 'M'): no BeamMP menu is needed. Progress comes to the player through
--     our toasts (we listen to BeamMP's UI.updateLoading, the 'LoadingInfo' text its menu would show).
--   * BeamMP's terms: accepted by the player in BeamMP's menu only. When they are not accepted yet (config.tos, or the
--     UI's localStorage tosAccepted) we open BeamMP's menu and CHECK in the page that its layout (.beammp-route of
--     BeamMPMain.vue) is on screen; the game's own move to its main menu at start closes a menu opened too early, so we
--     open it again until it stays. We never accept the terms for the player.
--   * Opening BeamMP's menu (or its server list) asks the BeamMP Launcher for the server list: packet 'B', whose handler
--     calls NetReset() and closes a connection still being set up (BeamMP-Launcher src/Network/Core.cpp case 'B').
--     BeamMP's Lua guards this only once the session started (isMPSession, packet 'L'). From our connectToServer until
--     then, our wrapper of MPCoreNetwork.requestServerList answers with BeamMP's cached list (sendBeamMPInfo), the same
--     thing BeamMP does in a session. A join that still does not start within JOIN_WAIT is tried once more.
-- BeamMP turns this mod off when the session's mods load (MPModManager.checkAllMods: not a server mod); the launcher
-- turns it on again before the next «Gioca online».
-- Facts read in github.com/BeamMP/BeamMP (tag v4.23.2 = commit 3340273) and BeamMP-Launcher (92f41b6).

local M = {}

local REQUEST = '/settings/magliasina/online_request.json'
local OFFICIAL = 'server.wintrymichi.ch'  -- our server: the panel showed it, so BeamMP's mod prompt is skipped
local MAX_AGE = 20 * 60          -- seconds between the click and the game reading the request
local GIVE_UP = 10 * 60          -- seconds of waiting in the game (BeamMP Launcher, terms, login) before giving up
local SESSION_CAP = 60 * 60      -- after the join started (download, map): stop listening after an hour at most
local JOIN_WAIT = 45             -- seconds from connectToServer to BeamMP's session start ('L') before one more try
local PROBE_EVERY = 2            -- seconds between two looks at the game's UI
local MENU_RETRY = 3             -- seconds between two tries to open BeamMP's menu
local MENU_TRIES = 12            -- tries before we only ask the player to open it by hand
local TAG = 'magliasinaOnline'
-- BeamMP's ui-vue route names (ui/ui-vue/mods/BeamMP/shared/constants.js): menu.beammp redirects to its launcher page,
-- then BeamMP's own router guard sends the player to the terms, the login or the server list.
local ROUTES = { 'menu.beammp', 'menu.beammp.launcher' }
-- Asks the UI page (where BeamMP's ui-vue runs; BeamMP itself uses be:executeJS there) whether BeamMP's menu layout is
-- rendered and whether its terms are accepted in localStorage, and calls us back through bngApi.engineLua.
local PROBE_JS = "(function(){try{var e=document.querySelector('.beammp-route');" ..
  "var v=!!(e&&e.getClientRects().length>0);var t=false;try{t=localStorage.getItem('tosAccepted')==='true'}catch(x){}" ..
  "bngApi.engineLua('if magliasinaOnline and magliasinaOnline.uiProbe then magliasinaOnline.uiProbe('+(v?'true':'false')+','+(t?'true':'false')+') end')" ..
  "}catch(x){}})()"

local req = nil                  -- the request being served, nil when there is nothing to do
local state = 'idle'             -- idle | launcher | menu | auth | connect | joining | session | done
local waited, tick, since = 0, 0, 0
local guestTried, toldLogin, askedAuth = false, false, false
local guestAt, tosToldAt = 0, nil
-- the UI: answers of our probe
local uiAnswers, uiVisible, uiStable, uiTosLocal = 0, false, 0, false
local probeAt, probeAsked = -100, 0
local menuTries, menuNextAt, toldMenu, menuMissed = 0, 0, false, false
local stableAt, reopens = -100, 0        -- when the menu was last seen staying; times it was opened again after that
-- the join
local joinTries, joinAt, ownLeave = 0, 0, false
local official = false
local listOrig, listFn = nil, nil         -- MPCoreNetwork.requestServerList and our wrapper
local loadOrig, loadFn = nil, nil         -- UI.updateLoading and our wrapper
local lastDl, lastDlAt, saidCopy, saidMap, saidLoading = nil, -100, false, false, {}

local function say(it, en) return (req and req.lang == 'en') and en or it end

--- A message to the player: a toast (BeamMP's own Lua uses guihooks 'toastrMsg' in 0.41) and the same text in the
--- game's message app (ui_message, shown in a level); both are logged, so beamng.log says what the player saw.
local function toast(kind, msg, ms)
  log('I', TAG, 'message to the player (' .. kind .. '): ' .. msg)
  local ok, err = pcall(function()
    guihooks.trigger('toastrMsg', { type = kind, title = 'MagliasinaNG', msg = msg,
                                    config = { timeOut = ms or 9000, closeButton = true } })
  end)
  if not ok then log('W', TAG, 'toastrMsg failed: ' .. tostring(err)) end
  if ui_message then pcall(ui_message, msg, math.floor((ms or 9000) / 1000), TAG, kind == 'warning' and 'warning' or 'info') end
end

local function address() return req.host .. ':' .. req.port end

-- ------------------------------------------------------------------------------------------- wrappers of BeamMP

--- While our connection is being set up (connectToServer sent, BeamMP's session not started), a server list request
--- would make the BeamMP Launcher close it (case 'B': NetReset). Answer it with BeamMP's cached list instead.
local function pendingJoin()
  return req ~= nil and state == 'joining' and not (MPCoreNetwork and MPCoreNetwork.isMPSession and MPCoreNetwork.isMPSession())
end

local function holdServerList()
  if not MPCoreNetwork or type(MPCoreNetwork.requestServerList) ~= 'function' then return end
  if MPCoreNetwork.requestServerList == listFn then return end
  listOrig = MPCoreNetwork.requestServerList  -- first time, or BeamMP's Lua was reloaded
  local orig = listOrig
  listFn = function(...)
    if pendingJoin() then
      log('W', TAG, 'BeamMP server list request held back while joining (it would close the connection being set up)')
      if MPCoreNetwork.sendBeamMPInfo then pcall(MPCoreNetwork.sendBeamMPInfo) end
      return
    end
    return orig(...)
  end
  MPCoreNetwork.requestServerList = listFn
end

local function releaseServerList()
  if listFn and MPCoreNetwork and MPCoreNetwork.requestServerList == listFn then MPCoreNetwork.requestServerList = listOrig end
  listOrig, listFn = nil, nil
end

--- BeamMP's loading text (UI.updateLoading, from the BeamMP Launcher's 'U' answers): download progress, «done», errors.
local function onLoadingText(data)
  if not req or (state ~= 'joining' and state ~= 'session') or type(data) ~= 'string' then return end
  if data:sub(1, 1) ~= 'l' then return end
  local msg = data:sub(2)
  if msg == '' or msg == 'start' or msg:match('^Loading%.*$') then return end
  local n, name, pct = msg:match('^Downloading Resource (%d+/%d+): (.-) %((%d+)')
  if n then
    if name ~= lastDl or waited - lastDlAt >= 15 then
      lastDl, lastDlAt = name, waited
      toast('info', say('Scarico le mod del server (' .. n .. '): ' .. name .. ' ' .. pct .. ' %',
                        'Downloading the server\'s mods (' .. n .. '): ' .. name .. ' ' .. pct .. ' %'), 16000)
    end
    return
  end
  if msg:match('^Loading Resource') then
    if not saidCopy then
      saidCopy = true
      toast('info', say('Preparo le mod del server…', 'Preparing the server\'s mods…'), 10000)
    end
    return
  end
  if msg == 'done' then
    if not saidMap then
      saidMap = true
      toast('info', say('Mod pronte: carico la mappa del server, ci vuole qualche minuto…',
                        'Mods ready: loading the server\'s map, it takes a few minutes…'), 30000)
    end
    return
  end
  if not saidLoading[msg] then                  -- anything else is a message of BeamMP: a refusal, a kick, an error
    saidLoading[msg] = true
    toast('warning', 'BeamMP: ' .. msg, 20000)
  end
end

local function listenLoading()
  if not UI or type(UI.updateLoading) ~= 'function' then return end
  if UI.updateLoading == loadFn then return end
  loadOrig = UI.updateLoading
  local orig = loadOrig
  loadFn = function(data, ...)
    local ok, err = pcall(onLoadingText, data)
    if not ok then log('W', TAG, 'loading text: ' .. tostring(err)) end
    return orig(data, ...)
  end
  UI.updateLoading = loadFn
end

local function stopListening()
  if loadFn and UI and UI.updateLoading == loadFn then UI.updateLoading = loadOrig end
  loadOrig, loadFn = nil, nil
end

local function finish(why)
  log('I', TAG, why)
  releaseServerList()
  stopListening()
  req = nil
  state = 'done'
end

-- ------------------------------------------------------------------------------------------------- the request

local function valid(r)
  if type(r) ~= 'table' or tonumber(r.version) ~= 1 then return false, 'unknown format' end
  if type(r.host) ~= 'string' or not r.host:match('^[%w%.%-]+$') or #r.host > 253 then return false, 'bad host' end
  local port = tonumber(r.port)
  if not port or port < 1 or port > 65535 or port ~= math.floor(port) then return false, 'bad port' end
  local age = os.time() - (tonumber(r.created) or 0)
  if age < -300 or age > MAX_AGE then return false, 'made ' .. tostring(age) .. ' s ago' end
  return true
end

--- Reads and removes the request file: a request is served once, whatever happens next.
local function readRequest()
  if not FS:fileExists(REQUEST) then return nil end
  local ok, r = pcall(jsonReadFile, REQUEST)
  FS:removeFile(REQUEST)
  if FS:fileExists(REQUEST) then
    log('W', TAG, 'request file could not be removed: not used (it would join again at every start)')
    return nil
  end
  local good, why = valid(ok and r or nil)
  if not good then
    log('W', TAG, 'request ignored: ' .. why)
    return nil
  end
  r.port = tonumber(r.port)
  return r
end

local function loggedIn()
  local a = MPCoreNetwork.getAuthResult and MPCoreNetwork.getAuthResult() or nil
  if type(a) ~= 'table' then return nil end
  if a.success == true or a.Auth == 1 then return true end
  if a.success == false or a.Auth == 0 then return false end
  return nil                     -- the BeamMP Launcher has not answered yet
end

local function tosAccepted()
  if uiTosLocal then return true end           -- BeamMP's UI keeps its own copy (localStorage tosAccepted)
  local ok, c = pcall(function() return MPConfig and MPConfig.getConfig and MPConfig.getConfig() end)
  return ok and type(c) == 'table' and c.tos == true
end

-- ----------------------------------------------------------------------------------------------------- the UI

--- Our look at the UI page; the answer comes back through M.uiProbe.
local function probeUI()
  if waited - probeAt < PROBE_EVERY then return end
  probeAt = waited
  probeAsked = probeAsked + 1
  local ok, err = pcall(function() be:executeJS(PROBE_JS) end)
  if not ok and probeAsked == 1 then log('W', TAG, 'cannot look at the UI (be:executeJS): ' .. tostring(err)) end
end

local function uiProbe(visible, tosLocal)
  uiAnswers = uiAnswers + 1
  if tosLocal == true and not uiTosLocal then
    uiTosLocal = true
    log('I', TAG, 'BeamMP terms accepted (UI localStorage)')
  end
  local was = uiVisible
  uiVisible = visible == true
  uiStable = uiVisible and uiStable + 1 or 0
  if uiVisible ~= was and req then log('I', TAG, 'BeamMP menu ' .. (uiVisible and 'on screen' or 'not on screen')) end
end

--- One try to open BeamMP's menu; every try and its way are logged (the game's router logs «Route not found» itself
--- when the route is not registered yet, without an error we could catch).
local function tryOpenMenu()
  menuTries = menuTries + 1
  local route = ROUTES[((menuTries - 1) % #ROUTES) + 1]
  local router = extensions and extensions.ui_router
  local how, ok, err
  if router and type(router.navigate) == 'function' then
    how = 'ui_router.navigate'
    ok, err = pcall(router.navigate, route)
  end
  if not ok then
    if how then log('W', TAG, 'ui_router.navigate(' .. route .. ') failed: ' .. tostring(err)) end
    how = 'ChangeState'
    ok, err = pcall(function() guihooks.trigger('ChangeState', { state = route }) end)
  end
  log('I', TAG, 'open BeamMP menu, try ' .. menuTries .. ': ' .. how .. ' ' .. route .. (ok and '' or (' failed: ' .. tostring(err))))
end

--- BeamMP's menu is needed only for what the player must do there: its terms, or the mod prompt of another server.
local function needMenu() return not official or not tosAccepted() end

local function greet()
  local who = (type(req.player) == 'string' and #req.player > 0) and req.player or nil
  local server = req.name or req.host
  toast('info', who and say('Ciao ' .. who .. ', entro nel server ' .. server .. '…', 'Hi ' .. who .. ', joining the server ' .. server .. '…')
                    or say('Entro nel server ' .. server .. '…', 'Joining the server ' .. server .. '…'), 8000)
end

-- ------------------------------------------------------------------------------------------------------ steps

local function connect()
  joinTries = joinTries + 1
  joinAt = waited
  holdServerList()
  listenLoading()
  state = 'joining'
  local skip = official
  log('I', TAG, 'connectToServer ' .. address() .. ', try ' .. joinTries .. (skip and ' (our server: BeamMP mod prompt skipped)' or ' (BeamMP mod prompt kept)'))
  MPCoreNetwork.connectToServer(req.host, req.port, req.name or req.host, skip)
  if skip then
    toast('info', say('Collegamento a ' .. address() .. '…', 'Connecting to ' .. address() .. '…'), 10000)
  else
    toast('info', say('Collegamento a ' .. address() .. '. BeamMP chiede di confermare il download delle mod del server: conferma nella sua finestra.',
                      'Connecting to ' .. address() .. '. BeamMP asks to confirm the download of the server\'s mods: confirm in its window.'), 30000)
  end
end

local function stepMenu()
  probeUI()
  if uiStable >= 2 then                       -- seen on screen twice in a row (~2 s): it stays
    state, since, stableAt = 'auth', waited, waited
    return
  end
  if uiAnswers == 0 and probeAsked >= 4 and not menuMissed then
    menuMissed = true                         -- no answer from the UI page: we cannot see the menu
    log('W', TAG, 'no answer from the UI page: cannot tell whether BeamMP menu is on screen')
  end
  if not uiVisible and menuTries < MENU_TRIES and waited >= menuNextAt then
    menuNextAt = waited + MENU_RETRY
    tryOpenMenu()
  end
  if not toldMenu and waited - since > 30 then
    toldMenu = true
    toast('warning', say('Apri il menu di BeamMP (Altro… → BeamMP) e accetta i suoi termini: poi l\'ingresso nel server continua da solo.',
                         'Open BeamMP\'s menu (More… → BeamMP) and accept its terms: then joining the server goes on by itself.'), 30000)
  end
  if menuMissed and menuTries >= 2 then       -- blind: go on, the player is asked to open it by hand
    state, since = 'auth', waited
  end
end

local function step()
  if state == 'launcher' or state == 'menu' or state == 'auth' or state == 'connect' then
    if MPCoreNetwork.isMPSession and (MPCoreNetwork.isMPSession() or MPCoreNetwork.isGoingMPSession()) then
      return finish('already in a BeamMP session: nothing to do')
    end
  end
  if state == 'launcher' then
    probeUI()                                 -- the UI page answers once it is up: our toasts are seen from then on
    if not MPCoreNetwork.isLauncherConnected() then return end
    if uiAnswers == 0 and waited - since < 15 then return end
    state, since, menuNextAt = 'menu', waited, waited
    greet()
    return
  end
  if state == 'menu' then
    if not needMenu() then state, since = 'auth', waited; return end
    return stepMenu()
  end
  if state == 'auth' then
    if needMenu() then probeUI() end          -- a localStorage acceptance counts as well
    -- BeamMP's terms come first: the player ticks them in BeamMP's own page (we never accept them for the player)
    if not tosAccepted() then
      -- closed again within 10 s of staying: the game's own move to its main menu, not the player: open it again
      if needMenu() and not menuMissed and not uiVisible and waited - stableAt < 10 and reopens < 3 then
        reopens = reopens + 1
        log('I', TAG, 'BeamMP menu closed again ' .. math.floor(waited - stableAt) .. ' s after it stayed: opening it again')
        state, since, uiStable, menuNextAt, menuTries = 'menu', waited, 0, waited, math.min(menuTries, MENU_TRIES - 3)
        return
      end
      if not tosToldAt or waited - tosToldAt > 120 then
        tosToldAt = waited
        toast('info', say('Accetta i termini di BeamMP nel suo menu (Altro… → BeamMP), poi l\'ingresso continua da solo.',
                          'Accept BeamMP\'s terms in its menu (More… → BeamMP), then joining goes on by itself.'), 30000)
      end
      return
    end
    local inn = loggedIn()
    if inn == true then
      state, since = 'connect', waited
      return
    end
    if inn == nil then
      -- the answer to BeamMP's own auto-login ('Nc') normally comes in a moment: ask once more after 10 s
      if not askedAuth and waited - since > 10 then askedAuth = true; MPCoreNetwork.autoLogin() end
      return
    end
    -- not logged in (terms accepted)
    if req.guest and not guestTried then
      guestTried, guestAt = true, waited
      log('I', TAG, 'not logged in: guest login (BeamMP\'s own guest button call)')
      MPCoreNetwork.login()
      return
    end
    if (not req.guest or waited - guestAt > 15) and not toldLogin then
      toldLogin = true
      toast('warning', say('Fai l\'accesso a BeamMP (anche come ospite): poi entro da solo nel server.',
                           'Log in to BeamMP (a guest is fine): then I join the server by myself.'), 20000)
    end
    return
  end
  if state == 'connect' then
    if waited - since < 1.5 then return end    -- let BeamMP take the login first
    return connect()
  end
  if state == 'joining' then
    holdServerList()                          -- again after a reload of BeamMP's Lua
    listenLoading()
    if MPCoreNetwork.isMPSession() then       -- 'L': the BeamMP Launcher has the server's mod list, BeamMP guards 'B' now
      releaseServerList()
      state, since = 'session', waited
      log('I', TAG, 'BeamMP session started after ' .. math.floor(waited - joinAt) .. ' s')
      toast('info', say('Collegato al server: preparo le mod e la mappa…', 'Connected to the server: preparing the mods and the map…'), 10000)
      return
    end
    -- with BeamMP's prompt kept (another server) the player may take a while to confirm it: no second try then
    if waited - joinAt < (official and JOIN_WAIT or GIVE_UP) then return end
    if official and joinTries < 2 then
      log('W', TAG, 'the join did not start in ' .. JOIN_WAIT .. ' s: leaving and trying once more')
      toast('warning', say('Il collegamento non è partito: riprovo…', 'The connection did not start: trying again…'), 10000)
      ownLeave = true
      pcall(MPCoreNetwork.leaveServer)          -- what BeamMP's own «Cancel» does: 'QS' to the BeamMP Launcher
      ownLeave = false
      state, since = 'connect', waited
      return
    end
    toast('warning', say('Non sono riuscito a entrare nel server. Entra a mano: Altro… → BeamMP, Direct Connect, ' .. address(),
                         'Could not join the server. Join by hand: More… → BeamMP, Direct Connect, ' .. address()), 30000)
    return finish('the join did not start after ' .. joinTries .. ' tries')
  end
  if state == 'session' then
    listenLoading()
    if waited - since > SESSION_CAP then return finish('still loading after an hour: stop listening') end
  end
end

local function onUpdate(dt)
  if not req then return end
  waited = waited + dt
  tick = tick + dt
  if tick < 0.5 then return end
  tick = 0
  if waited > GIVE_UP and state ~= 'joining' and state ~= 'session' then
    toast('warning', say('Non sono riuscito a entrare da solo nel server. Entra a mano: Altro… → BeamMP, Direct Connect, ' .. address(),
                         'Could not join the server by myself. Join by hand: More… → BeamMP, Direct Connect, ' .. address()), 30000)
    return finish('gave up after ' .. math.floor(waited) .. ' s in state ' .. state)
  end
  if not MPCoreNetwork then return end        -- BeamMP's extensions are not loaded (yet)
  local ok, err = pcall(step)
  if not ok then finish('error: ' .. tostring(err)) end
end

-- BeamMP's own hooks (MPCoreNetwork: extensions.hook('onBeamMPServerLeave') in leaveServer, 'onBeamMPPostJoin' in
-- runPostJoin once the map is loaded)
local function onBeamMPServerLeave()
  if not req or ownLeave or (state ~= 'joining' and state ~= 'session') then return end
  toast('warning', say('Il collegamento al server si è interrotto. Riprova con «Gioca online» o entra a mano: Altro… → BeamMP, Direct Connect, ' .. address(),
                       'The connection to the server was closed. Try «Play online» again or join by hand: More… → BeamMP, Direct Connect, ' .. address()), 30000)
  finish('BeamMP left the server in state ' .. state)
end

local function onBeamMPPostJoin()
  if not req then return end
  toast('info', say('Sei nel server ' .. (req.name or req.host) .. '. Buon divertimento!',
                    'You are on the server ' .. (req.name or req.host) .. '. Have fun!'), 8000)
  finish('joined: map loaded')
end

local function onExtensionLoaded()
  if req then return end                      -- a Lua reload: the state came back through onDeserialized
  req = readRequest()
  if req then
    official = req.host:lower() == OFFICIAL
    state, waited, tick, since = 'launcher', 0, 0, 0
    log('I', TAG, 'join request for ' .. address() .. ', guest ' .. tostring(req.guest) .. (official and ', our server' or ''))
  end
end

local function onExtensionUnloaded()
  if req and state ~= 'session' then log('W', TAG, 'unloaded in state ' .. state) end
  releaseServerList()
  stopListening()
end

local function onSerialize()
  releaseServerList()                         -- a new copy of this file installs its own
  stopListening()
  return { req = req, state = state, waited = waited, guestTried = guestTried, joinTries = joinTries,
           joinAt = joinAt, tosLocal = uiTosLocal }
end

local function onDeserialized(d)
  if type(d) ~= 'table' or type(d.req) ~= 'table' or d.state == 'done' then return end
  req, state, waited, guestTried = d.req, d.state or 'launcher', tonumber(d.waited) or 0, d.guestTried == true
  official = type(req.host) == 'string' and req.host:lower() == OFFICIAL
  joinTries, joinAt, uiTosLocal = tonumber(d.joinTries) or 0, tonumber(d.joinAt) or 0, d.tosLocal == true
  since, tick, menuNextAt, probeAt = waited, 0, waited, -100
end

M.onUpdate = onUpdate
M.onExtensionLoaded = onExtensionLoaded
M.onExtensionUnloaded = onExtensionUnloaded
M.onSerialize = onSerialize
M.onDeserialized = onDeserialized
M.onBeamMPServerLeave = onBeamMPServerLeave
M.onBeamMPPostJoin = onBeamMPPostJoin
M.uiProbe = uiProbe                          -- called back by PROBE_JS from the UI page
M.state = function() return state end        -- for the tests

return M
