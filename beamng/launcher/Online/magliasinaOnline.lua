-- MagliasinaNG launcher: «Gioca online» in one click (launcher 1.6, beamng/launcher/MainWindow.Online.cs).
--
-- The launcher writes this extension into <user>/mods/magliasina_online.zip and, for each click on «Gioca online», a
-- one-shot request <user>/settings/magliasina/online_request.json; then it starts the BeamMP Launcher, which starts the
-- game. Here, in the game:
--   * no request file (every normal game start): nothing happens;
--   * a request older than 20 minutes or not valid: removed, nothing happens;
--   * a fresh request: the file is removed at once (one join per click, also after a Lua reload), then we wait for
--     BeamMP's own extension MPCoreNetwork to be connected to the BeamMP Launcher and logged in, and call its
--     MPCoreNetwork.connectToServer(host, port, name, false), the function of BeamMP's own Direct Connect.
-- Login: a player logged in to a BeamMP account (or auto-logged in by the key the BeamMP Launcher keeps) joins with it.
-- A player not logged in is logged in as a guest with MPCoreNetwork.login(), the call of BeamMP's own «guest» button,
-- but only when the request allows it and the player accepted BeamMP's terms before (MPConfig config.tos); otherwise
-- BeamMP's menu shows its terms and login page and we join as soon as the player is logged in.
-- BeamMP's download security prompt is not skipped (skipModWarning = false). That prompt and BeamMP's terms page are
-- drawn by BeamMP's menu (ui-vue route menu.beammp, layout BeamMPMain.vue), whose UI listens to the prompt event
-- (onBeamMPDownloadSecurityPrompt) only after that layout was mounted once: so we open the menu, wait until it is really
-- there (it calls MPConfig.getFavorites() when it mounts, and only then), wait for the terms (config.tos) and the login,
-- and only then call connectToServer. First test in the game (2026-12-22): «Route not found: menu.beammp» when the
-- menu was opened at the moment the BeamMP Launcher connected (BeamMP's UI registers its routes later), the prompt
-- event was lost and the join stayed waiting; see docs/lezioni/launcher.md.
-- BeamMP turns this mod off when the session starts (MPModManager.checkAllMods: it is not a server mod); the launcher
-- turns it on again before the next «Gioca online».
-- Facts read in github.com/BeamMP/BeamMP (lua/ge/extensions/MPCoreNetwork.lua, MPConfig.lua, MPModManager.lua,
-- ui/ui-vue/mods/BeamMP/index.js, routes.js, shared/beammpState.js, layouts/BeamMPMain.vue; commit 3340273 = tag v4.23.2): see docs/lezioni/launcher.md.

local M = {}

local REQUEST = '/settings/magliasina/online_request.json'
local MAX_AGE = 20 * 60          -- seconds between the click and the game reading the request
local GIVE_UP = 10 * 60          -- seconds of waiting in the game (menu, terms, login) before giving up
local MENU_RETRY = 4             -- seconds between two tries to open BeamMP's menu
local MENU_TRIES = 8             -- tries before we only ask the player to open it by hand
local TAG = 'magliasinaOnline'
-- BeamMP's ui-vue route names (ui/ui-vue/mods/BeamMP/shared/constants.js): menu.beammp redirects to its launcher page,
-- then BeamMP's own router guard sends the player to the terms, the login or the server list.
local ROUTES = { 'menu.beammp', 'menu.beammp.launcher' }

local req = nil                  -- the request being served, nil when there is nothing to do
local state = 'idle'             -- idle | launcher | menu | auth | connect | done
local waited, tick, since = 0, 0, 0
local guestTried, toldLogin, askedAuth = false, false, false
local guestAt, tosToldAt = 0, nil
local menuSeen, menuTries, menuNextAt, toldMenu = false, 0, 0, false
local probeOrig, probeFn = nil, nil   -- MPConfig.getFavorites and our wrapper around it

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

--- MPConfig.getFavorites() is called by BeamMP's menu layout when it mounts (BeamMPMain.vue onMounted -> loadFavorites),
--- right after the layout registered its UI listeners: our marker that the menu is really there.
local function removeProbe()
  if probeFn and MPConfig and MPConfig.getFavorites == probeFn then MPConfig.getFavorites = probeOrig end
  probeOrig, probeFn = nil, nil
end

local function installProbe()
  if not MPConfig or type(MPConfig.getFavorites) ~= 'function' then return false end
  if MPConfig.getFavorites == probeFn then return true end
  probeOrig = MPConfig.getFavorites           -- first time, or BeamMP's Lua was reloaded
  local orig = probeOrig
  probeFn = function(...)
    if not menuSeen and req then log('I', TAG, 'BeamMP menu is open (it asked for its favourites)') end
    menuSeen = true
    return orig(...)
  end
  MPConfig.getFavorites = probeFn
  return true
end

local function finish(why)
  log('I', TAG, why)
  removeProbe()
  req = nil
  state = 'done'
end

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
  local ok, c = pcall(function() return MPConfig and MPConfig.getConfig and MPConfig.getConfig() end)
  return ok and type(c) == 'table' and c.tos == true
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

local function greet()
  local who = (type(req.player) == 'string' and #req.player > 0) and req.player or nil
  local server = req.name or req.host
  toast('info', who and say('Ciao ' .. who .. ', entro nel server ' .. server .. '…', 'Hi ' .. who .. ', joining the server ' .. server .. '…')
                    or say('Entro nel server ' .. server .. '…', 'Joining the server ' .. server .. '…'), 6000)
end

local function step()
  if MPCoreNetwork.isMPSession and (MPCoreNetwork.isMPSession() or MPCoreNetwork.isGoingMPSession()) then
    return finish('already in a BeamMP session: nothing to do')
  end
  if state == 'launcher' then
    installProbe()                            -- the menu may be mounted before the BeamMP Launcher connects
    if not MPCoreNetwork.isLauncherConnected() then return end
    state, since, menuNextAt = 'menu', waited, waited
    return
  end
  if state == 'menu' then
    local probing = installProbe()
    if menuSeen and menuTries > 0 then        -- open it at least once: the player must see the terms and the prompt
      state, since = 'auth', waited
      greet()
      return
    end
    if not probing and menuTries > 0 and waited - since > 5 then
      -- no MPConfig.getFavorites (another BeamMP version): we cannot see the menu, carry on as before
      log('W', TAG, 'cannot tell whether BeamMP menu is open (no MPConfig.getFavorites): going on')
      menuSeen = true
      return
    end
    if menuTries < MENU_TRIES and waited >= menuNextAt then
      menuNextAt = waited + MENU_RETRY
      tryOpenMenu()
    end
    if not toldMenu and waited - since > 20 then
      toldMenu = true
      toast('warning', say('Apri il menu di BeamMP (Altro… → BeamMP): poi l\'ingresso nel server continua da solo.',
                           'Open BeamMP\'s menu (More… → BeamMP): then joining the server goes on by itself.'), 30000)
    end
    return
  end
  if state == 'auth' then
    -- BeamMP's terms come first: the player ticks them in BeamMP's own page (we never accept them for the player)
    if not tosAccepted() then
      if not tosToldAt or waited - tosToldAt > 120 then
        tosToldAt = waited
        toast('info', say('Accetta i termini di BeamMP, poi l\'ingresso continua da solo.',
                          'Accept BeamMP\'s terms, then joining goes on by itself.'), 30000)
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
    if waited - since < 1.5 then return end    -- let BeamMP's menu take the login first
    log('I', TAG, 'connectToServer ' .. req.host .. ':' .. req.port .. ' (BeamMP download prompt kept)')
    MPCoreNetwork.connectToServer(req.host, req.port, req.name or req.host, false)
    toast('info', say('Collegamento a ' .. req.host .. ':' .. req.port .. '. BeamMP chiede di confermare il download delle mod del server: conferma nella sua finestra (se non la vedi: Altro… → BeamMP).',
                      'Connecting to ' .. req.host .. ':' .. req.port .. '. BeamMP asks to confirm the download of the server\'s mods: confirm in its window (if you do not see it: More… → BeamMP).'), 30000)
    return finish('join requested')
  end
end

local function onUpdate(dt)
  if not req then return end
  waited = waited + dt
  tick = tick + dt
  if tick < 0.5 then return end
  tick = 0
  if waited > GIVE_UP then
    toast('warning', say('Non sono riuscito a entrare da solo nel server. Entra a mano: Multiplayer, Direct Connect, ' .. req.host .. ':' .. req.port,
                         'Could not join the server by myself. Join by hand: Multiplayer, Direct Connect, ' .. req.host .. ':' .. req.port), 30000)
    return finish('gave up after ' .. math.floor(waited) .. ' s in state ' .. state)
  end
  if not MPCoreNetwork then return end        -- BeamMP's extensions are not loaded (yet)
  local ok, err = pcall(step)
  if not ok then finish('error: ' .. tostring(err)) end
end

local function onExtensionLoaded()
  if req then return end                      -- a Lua reload: the state came back through onDeserialized
  req = readRequest()
  if req then
    state, waited, tick, since = 'launcher', 0, 0, 0
    log('I', TAG, 'join request for ' .. req.host .. ':' .. req.port .. ', guest ' .. tostring(req.guest))
  end
end

local function onExtensionUnloaded()
  removeProbe()
end

local function onSerialize()
  removeProbe()                               -- a new copy of this file installs its own
  return { req = req, state = state, waited = waited, guestTried = guestTried, menuSeen = menuSeen }
end

local function onDeserialized(d)
  if type(d) ~= 'table' or type(d.req) ~= 'table' or d.state == 'done' then return end
  req, state, waited, guestTried = d.req, d.state or 'launcher', tonumber(d.waited) or 0, d.guestTried == true
  menuSeen = d.menuSeen == true
  since, tick, menuNextAt = waited, 0, waited
end

M.onUpdate = onUpdate
M.onExtensionLoaded = onExtensionLoaded
M.onExtensionUnloaded = onExtensionUnloaded
M.onSerialize = onSerialize
M.onDeserialized = onDeserialized
M.state = function() return state end        -- for the tests

return M
