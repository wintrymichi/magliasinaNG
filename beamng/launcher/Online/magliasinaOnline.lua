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
-- BeamMP's download security prompt is not skipped (skipModWarning = false).
-- BeamMP turns this mod off when the session starts (MPModManager.checkAllMods: it is not a server mod); the launcher
-- turns it on again before the next «Gioca online».
-- Facts read in github.com/BeamMP/BeamMP (lua/ge/extensions/MPCoreNetwork.lua, MPConfig.lua, MPModManager.lua,
-- ui/ui-vue/mods/BeamMP/shared/beammpState.js, commit 3340273 of Dec 2026): see docs/lezioni/launcher.md.

local M = {}

local REQUEST = '/settings/magliasina/online_request.json'
local MAX_AGE = 20 * 60          -- seconds between the click and the game reading the request
local GIVE_UP = 10 * 60          -- seconds of waiting in the game (login, terms) before giving up
local TAG = 'magliasinaOnline'

local req = nil                  -- the request being served, nil when there is nothing to do
local state = 'idle'             -- idle | launcher | auth | connect | done
local waited, tick, since = 0, 0, 0
local guestTried, toldLogin, toldTos, askedAuth, opened = false, false, false, false, false
local guestAt = 0

local function say(it, en) return (req and req.lang == 'en') and en or it end

local function toast(kind, msg, ms)
  pcall(function()
    guihooks.trigger('toastrMsg', { type = kind, title = 'MagliasinaNG', msg = msg, config = { timeOut = ms or 9000 } })
  end)
end

local function finish(why)
  log('I', TAG, why)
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

--- BeamMP's menu: its terms, login page, download prompt and loading screen are drawn there.
local function openBeamMPMenu()
  if opened then return end
  opened = true
  local ok = pcall(function() extensions.ui_router.navigate('menu.beammp') end)
  if not ok then pcall(function() guihooks.trigger('ChangeState', { state = 'menu.beammp' }) end) end
end

local function step()
  if MPCoreNetwork.isMPSession and (MPCoreNetwork.isMPSession() or MPCoreNetwork.isGoingMPSession()) then
    return finish('already in a BeamMP session: nothing to do')
  end
  if state == 'launcher' then
    if not MPCoreNetwork.isLauncherConnected() then return end
    state, since = 'auth', waited
    openBeamMPMenu()
    local who = (type(req.player) == 'string' and #req.player > 0) and req.player or nil
    local server = req.name or req.host
    toast('info', who and say('Ciao ' .. who .. ', entro nel server ' .. server .. '…', 'Hi ' .. who .. ', joining the server ' .. server .. '…')
                      or say('Entro nel server ' .. server .. '…', 'Joining the server ' .. server .. '…'), 6000)
    return
  end
  if state == 'auth' then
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
    -- not logged in
    if req.guest and not guestTried and tosAccepted() then
      guestTried, guestAt = true, waited
      log('I', TAG, 'not logged in: guest login (BeamMP\'s own guest button call)')
      MPCoreNetwork.login()
      return
    end
    if not tosAccepted() and not toldTos then
      toldTos = true
      openBeamMPMenu()
      toast('info', say('Accetta i termini di BeamMP ed entra (anche come ospite): poi entro da solo nel server.',
                        'Accept BeamMP\'s terms and log in (a guest is fine): then I join the server by myself.'), 20000)
    elseif tosAccepted() and (not req.guest or (guestTried and waited - guestAt > 15)) and not toldLogin then
      toldLogin = true
      openBeamMPMenu()
      toast('warning', say('Fai l\'accesso a BeamMP (anche come ospite): poi entro da solo nel server.',
                           'Log in to BeamMP (a guest is fine): then I join the server by myself.'), 20000)
    end
    return
  end
  if state == 'connect' then
    if waited - since < 1.5 then return end    -- let BeamMP's menu take the login first
    log('I', TAG, 'connectToServer ' .. req.host .. ':' .. req.port)
    MPCoreNetwork.connectToServer(req.host, req.port, req.name or req.host, false)
    toast('info', say('Collegamento a ' .. req.host .. ':' .. req.port .. '. Se BeamMP chiede di scaricare le mod del server, conferma.',
                      'Connecting to ' .. req.host .. ':' .. req.port .. '. If BeamMP asks to download the server\'s mods, confirm.'), 12000)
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

local function onSerialize()
  return { req = req, state = state, waited = waited, guestTried = guestTried }
end

local function onDeserialized(d)
  if type(d) ~= 'table' or type(d.req) ~= 'table' or d.state == 'done' then return end
  req, state, waited, guestTried = d.req, d.state or 'launcher', tonumber(d.waited) or 0, d.guestTried == true
  since, tick = waited, 0
end

M.onUpdate = onUpdate
M.onExtensionLoaded = onExtensionLoaded
M.onSerialize = onSerialize
M.onDeserialized = onDeserialized
M.state = function() return state end        -- for the tests

return M
