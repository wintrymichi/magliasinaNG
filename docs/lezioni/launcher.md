# Launcher

The Windows launcher (beamng/launcher).

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Building the launcher

- WPF on .NET Framework 4.8 (380 KB exe, nothing to install) instead of a self-contained .NET 10 exe like Ticino
  Server (55 MB). Built only on the windows runner (launcher.yml): the cloud cannot get a .NET SDK (dot.net and
  builds.dotnet.microsoft.com answer proxy 403).
- JavaScriptSerializer (System.Web.Extensions) needs a reference to System.Web too, or the XAML compiler stops with
  MC1000 "Could not find assembly 'System.Web'" (first build).
- An implicit `TextBlock` style with a Foreground in App.xaml also styles the text a Button's ContentPresenter makes:
  the white label of the big blue button came out dark. Set Foreground/FontFamily on the Window (they inherit).
- Screenshots drawn through a VisualBrush of the window content were stretched to the content's bounds (the photo
  overflows its clip): the right edge of the window was cut. Render the content itself (RenderTargetBitmap.Render).
- JavaScriptSerializer.DeserializeObject returns JSON arrays as object[], not ArrayList: the launcher's first
  leaderboard code tested `is ArrayList`, read no runs and sent nothing ("sent 0") in the build test.

## Releases and channels

- The release "nightly" keeps its published_at (12 Dec) while its zips are replaced: the date of a version is the
  newest updated_at of its map zips.
- The launcher's release "launcher" is a normal release created with `--latest=false`: the map's newest release must
  stay "latest". The launcher picks the stable map as the newest non-prerelease release that has a magliaso_pura zip,
  so a release without a map never counts.
- The launcher read one page of 40 releases: with the build's token the many draft "foto-*" reference releases count
  too and pushed the nightly to place 44 (install test "no release for nightly", 2026-12-18). Players (no token) do not
  see drafts, but now the page is 100 and the nightly is read by its tag when the page misses it.
- launcher.yml's install test had the nightly's db.json entry hard-coded as magliaso_pura_v3.2_nightly: with the v3.4
  nightly "nightly not turned on" failed though the launcher was right. And it read 40 releases, a page the draft
  foto-* releases fill: "stable : 0 of 0 zips", so the switch to stable was silently never tested. Build such test data
  from the real release, 100 per page.

## Tests on the PC and game facts

- The 0.41 user folder could not be checked on the PC (shared, off): the launcher reads startup.ini UserPath, then
  %LOCALAPPDATA%\BeamNG\BeamNG.drive\current (the default since 0.37), then the older numbered folders; Settings can
  set it by hand. Check it on the first PC test.
- First PC test (the main PC, 0.41.0, 2026-12-17): user folder %LOCALAPPDATA%\BeamNG\BeamNG.drive\current confirmed
  (startup.ini UserPath empty); Play loaded the map in 85 s. Found: `--update-only` restarted the new exe with its
  WINDOW (the workflow test hid it with MAGLIASINA_EXIT_AFTER_UPDATE): now `--after-update --exit`, and the test checks
  no launcher is left open. A fresh config showed "Not installed" with a nightly in mods (adoption tried only the shown
  channel): it tries the other channel too. Downloads, cancels and failures were not logged at all (michi's own try
  left only two log lines and a half download): logged now. The v3.2 stable zips are the nightly's bytes under other
  names and the switch downloaded 2.3 GB again: an installed zip with the same sha256 is hard-linked into the .part.
- Lowest graphics after a crash (launcher 1.2.0): facts read on the main PC (0.41, lua/ge/extensions/core/settings):
  Texture has only Lowest/Low/Normal, Lighting has no Normal, Shadows also Disabled, GraphicPostfxQuality is deprecated,
  the game's Lowest preset does not touch the AA. The player's settings are <user>\settings\settings.json (only the keys
  the player changed). Crash dumps are Windows' %LOCALAPPDATA%\CrashDumps\BeamNG.drive.x64.exe.*.dmp, not in the user or
  game folder (temp\crashReports\Logs was empty); a normal exit ends beamng.log with "engine::MainLoop::shutdown".
  Keys whose exact names were not read from the code (Terrain/Clustered/DynReflection/...) are set only when the
  player's file already has them.
- Launcher 1.3 (2026-12-20, read on the main PC's 0.41 lua folder): the game's graphics presets are
  `lua/ge/extensions/core/settings/settingsPresets.json` (Lowest/Low/Normal/High/Ultra/SteamDeck; the real key names are
  GraphicDynReflectionQuality, GraphicDynMirrorsQuality, GraphicCloudsQuality, not the ...Reflection/Mirrors/Clouds the
  1.2 code guessed). The spawn point of a level is `<user>/settings/cloud/game-state.json`
  levels.<level>.defaultSpawnPointName (setSpawnpoint.lua, read by spawn.lua also with `-level`). `-level` goes through
  core_loadMapCmd (waits for the mod manager); `-lua <code>` and `-onLevelLoad_ext` exist too. Traffic keys of
  settings.json: trafficAmount (0 = auto by CPU), trafficParkingAmount, trafficExtraAmount, trafficSimpleVehicles.
- Report.Make fell back to the launcher's folder when the folder it was given did not exist yet (an Exists check before
  CreateDirectory): the build's report test found no zip.
- Report.GameVersion (1.3.0 PC test, 2026-12-20) took the first beamng.log line with "ersion" in it:
  `Version::saveStoredVersion| Saving version '0.41.0.0' to ini file 'C:\Users\<name>\...'`, so the user name went into
  the prefilled GitHub issue. It now takes only the number (regex). Anything written into a public issue: check it holds
  no path. The GPU line listed the virtual display drivers too (filtered), and the versions list showed the test
  pre-release optimization-test (only non-prereleases + nightly now).

## Settings, updates, statistics

- Launcher statistics (GA4 Measurement Protocol, PR #140): the api secret comes only from the repo secret
  LAUNCHER_GA_SECRET, written into StatsSecret.cs by launcher.yml at build time (never in git, never in chat). The first
  `--stats-check` failed: Google wants client_id as `<number>.<number>` ("ci-check" was refused); the build now checks
  every event against /debug/mp/collect. A new branch building the launcher must be added to launcher.yml's push
  branches, or nothing runs.
- Launcher 1.0.0 does not update itself without a click (or AutoUpdate on): on 2026-12-18 a 1.0.0 only logged
  "launcher on GitHub: 1.1.0, this one: 1.0.0.0" and sent no statistics. Do not tell michi that installed launchers
  update by themselves.
- Changing a default in Settings does not reach existing players: launcher.json stores every property, so the old
  AutoUpdate=false stayed. JavaScriptSerializer leaves a missing key at the initializer's value, so a migration flag
  cannot be told missing from the object: Settings.Load looks for the key ("AutoUpdateDefault13") in the text.
- Ads in the launcher (michi asked for Google Ads, 2026-12-20): AdSense forbids ads in desktop software, also in an
  embedded browser, and AdMob is for mobile apps only. The launcher's «Notizie sul sito» link opens web/news.html in the browser
  instead, where AdSense ran until 2026-12-25. A sixth item in the site's top bar (News) wrapped the 1280 px header onto two lines and
  pushed German past 1100 px: News is a footer link, not a top-bar item. Measure the header at 1100/1280/1440 after
  adding a page.

## Ticino installer without a window, time left (1.10.0, 2026-12-23)

- The Ticino's install_ticino.ps1 runs hidden (CreateNoWindow, stdout and stderr read all the time: curl draws its bar on
  stderr and a full pipe would stop it). No change to the script was needed: its `[i/n] name (size)` lines say which zip
  it is at, the size of `<user>\ticino_download\<zip>.part` gives the bytes. Changing the wording of those lines in
  install_ticino.ps1 breaks the bar: keep them, or change Core/TicinoInstall.cs too.
- Without a window the player cannot close it any more, and killing powershell.exe leaves its curl.exe downloading: both
  are in a job object (Core/Job.cs) that ends them when the player cancels or the launcher closes or dies. In the last
  step (db.json, helper, install.json) the job no longer kills.
- The time left of the Ticino comes from the mean of the last 3 minutes, sha256 checks included; the speed shown from
  the last 10 seconds. A part of an earlier try or a zip already there must not count as speed (Speed.Rebase).
- First CI run: "Get-FileHash is not recognized". Windows PowerShell 5.1 started under PowerShell 7 inherits its
  PSModulePath and loads the wrong modules: the launcher removes that variable for its powershell.exe.
- Same run: the first seconds showed "477 KB/s, 50 min left", because the installer's checks before the download were in
  the measured window: Speed.Restart when a download starts.
- Testing 52 GB on the runner: sparse files of the right size plus the installer's own checked.json (key
  `sha|size|LastWriteTimeUtc.Ticks`) make it take every zip but two as checked.

## Ticino mods off by default (1.11, 2026-12-23)

- michi: the game "takes forever" to start with the Ticino in mods. Measured in the main PC's beamng.log (0.41): 86 of
  the 93 s before the menu are the mount of the ~90 zips and the notice of their 692,811 files (modmanager.lua initDB). A mod
  with `active: false` in mods\db.json is neither mounted nor announced, only its file list is read.
- The game reads db.json once at its start and writes it from memory at every mod change: turn mods on before the start
  and off only when the game has ended. A zip that is not in db.json is taken as new and ACTIVE: an entry with the
  game's own key (path inside mods, lower case, no slashes, no .zip) has to be added to keep it off.
- The start_ticino.ps1 installed until December 2026 does not turn the mods on: with them off, the desktop shortcut
  «Start Ticino» finds no level. The one on branch `ticino` (Enable-TicinoMods) does. In-game tests that start the game
  with `-level ticino` must turn the mods on first (`MagliasinaNG.exe --ticino-play`, or db.json).

- 1.17.1: the Ticino is hidden from everybody, also from who has it installed (michi, 2026-12-24). "Hidden for who does not have
  it" was not enough. The switch is `ShowTicino` in launcher.json (`--ticino-tab on|off`): every new place that names the
  Ticino in the window has to look at it, and RELEASE.md must not mention it. `--ticino-play` works without the tab.

## Players without the game

- Players without BeamNG.drive pressed «Install», downloaded 2+ GB that could not run and asked michi on Instagram
  (2026-12-21). Since 1.5.2 the buttons first look for the game (Locate again, it may have been installed while the
  launcher was open) and otherwise show the NoGamePanel pop-up (Steam store link, pick the folder by hand). The footer
  line «BeamNG.drive non trovato» alone was not enough: people do not read the footer.

## BeamMP / Online panel

Launcher 1.6 (2026-12-22). Facts read in the BeamMP-Launcher sources (github.com/BeamMP/BeamMP-Launcher, commit 92f41b6
of Nov 2026, src/Network/Resources.cpp; `git clone --depth 1` works from the cloud) and on the official server.

- The official server is `server.wintrymichi.ch:30814`, run on the Ubuntu server by the systemd unit `beammp`
  (beamng/beammp/server has its updater). Its map zips have the release's names (magliaso_pura_vX.Y[_skin].zip).
- The BeamMP Launcher keeps server mods in its CachingDirectory (Launcher.cfg beside BeamMP-Launcher.exe, default
  `./Resources`, RELATIVE TO THE WORKING FOLDER: start it with WorkingDirectory = its own folder) under
  `<stem>-<first 8 hex of the server's sha256>.zip`. A cached file is used only when its FULL sha256 equals the
  server's; then it is copied (`.tmp` + rename) into `<user>/mods/multiplayer` on every join, 2.5 GB each time.
- On a hash mismatch it downloads the mod again INTO THE SAME PATH with
  `std::ofstream OutFile(PathToSaveTo, std::ios::binary | std::ios::trunc)` (in place, no temporary name). The first
  1.6.0 code hard-linked the installed zip into the cache after checking only its size: a damaged installed zip of the
  right size would have been truncated and rewritten through the link, and a cut download (a client did disconnect with
  "Broken pipe" while downloading a mod from the official server) would have left the player's installed zip broken.
  Now the launcher hashes the installed zip against the release's sha256 (with progress), skips a damaged one, and
  puts a COPY into the cache (a hard link left by an earlier build is replaced by a copy). Disk cost: the installed zip,
  the cache copy and BeamMP's session copy in mods/multiplayer.
- With its deleteDuplicateMods option the BeamMP Launcher drops only older cached copies of a name the server still
  has; old Magliaso versions stay forever. The launcher removes cached `magliaso_pura*-xxxxxxxx.zip` whose name is not
  one of the server's current mods (only our map's names, never other mods).
- The BeamMP Launcher has no argument or URI to join a server directly. Since 1.6.0 «Gioca online» joins through our
  own in-game extension (below); the panel still shows the address and a copy button for a join by hand.
- During a session BeamMP deactivates the player's own mods (the Magliaso zip in mods too) and does not turn them back
  on afterwards: «Play» in the launcher turns the map on again. Installer.FixDb ignores the db.json entries of
  `/mods/multiplayer/` (BeamMP's session copies, keys like `multiplayermagliaso_pura_vX`), or it took them for the
  player's map.
- The server's state comes from a TCP connection that sends the byte `I`: the reply is a 4-byte little-endian length
  and the JSON of the server's LAST HEARTBEAT to the BeamMP backend (players, playerslist "a;b;", modlist
  "/name;/name2;" without .zip, ...). It can be ~30 s old (players joined since are missing), and it is an empty JSON
  when the server's InformationPacket setting is false (the panel then shows only "online").
- PrepareCache runs in Task.Run: it must not touch the Settings object (the first version set f.Sha256 and called
  Save() on the worker thread, racing with the UI thread's saves). It now takes a copy of the list and returns the
  computed hashes; the UI thread stores them. Async handlers of the panel (the 15 s timer, «Install this version»,
  «Play online») catch and log everything and show a short message in the panel: an exception leaving an `async void`
  handler only reached App.OnUnhandled's bare error box (raw .NET message), and every 15 s from the timer.

### «Gioca online» in one click (1.6.0, 2026-12-22)

Facts read in the sources (`git clone --depth 1`): github.com/BeamMP/BeamMP (the game mod) commit 3340273 of 15 Dec
2026, BeamMP-Launcher 92f41b6 (Nov 2026), BeamMP-Server f55931d (Sep 2026). beammp.com, backend.beammp.com and
auth.beammp.com answer proxy 403 from the cloud: nothing there could be tried from the container, only on the windows
runner (backend) and in the game.

- Installing BeamMP: beammp.com's download button could not be read (403). BeamMP-Launcher updates ITSELF from
  `https://backend.beammp.com/builds/launcher?download=true&pk=&branch=default`, with the sha256 from
  `.../sha/launcher?branch=default&pk=` (src/Startup.cpp CheckForUpdates; branch "default" is what a new Launcher.cfg
  has, src/Config.cpp ConfigInit). Its own check of a download: WinVerifyTrust must answer CERT_E_UNTRUSTEDROOT (the
  certificate is SELF-SIGNED, so Windows never answers "trusted"; VerifySignature) and the signer certificate's SHA-256
  must be 937f055b...26da33 with public key SHA-256 2afad4a5...ffde99 (CheckThumbprint). The launcher downloads that exe
  into %APPDATA%\BeamMP-Launcher (where BeamMP's installer puts it) and does the same checks (Core/BeamMPJoin.cs); no
  silent-installer flag was needed. The exe updates itself at every start from the same URLs. First CI run (run
  51040905141): BeamMP-Launcher 2.8.1, 8 349 640 bytes, all checks passed; Get-AuthenticodeSignature says "UnknownError"
  with signer "CN=BeamMP Mod Team" for this GOOD exe (self-signed root): do not read that as tampering.
- First screenshots of the one-click panel: «Gioca online» sat under the name, address and BeamMP blocks, below the
  fold at 1000x700; the progress of the BeamMP download was below it too. The button and its message now come right
  after the server card, then BeamMP's line (with the bar), the name, the address for a join by hand.
- Licence: BeamMP-Launcher and the BeamMP mod are AGPL-3.0. Bundling the exe in ours would be allowed with its licence
  and a source offer, but it would freeze an old launcher (BeamMP refuses old clients) and mix our CC BY-NC exe with
  AGPL: we download it, never bundle it. Our Lua only calls BeamMP's public functions at runtime and copies none of its code.
- The BeamMP Launcher passes every argument after `--` (or `--game`) to BeamNG.drive, joined with spaces WITHOUT
  quoting (src/GameStart.cpp StartGame): a `-lua "<code with spaces>"` would break. Not used.
- Login (BeamMP mod lua/ge/extensions/MPCoreNetwork.lua): when the game connects to the BeamMP Launcher
  (onLauncherConnected) it sends `Nc` (autoLogin); the launcher answers `N{"Auth":0|1,...}` (src/Network/Core.cpp case
  'N'), kept in MPCoreNetwork.getAuthResult(). A saved account key (file `key` beside the exe) logs in by itself
  (src/Security/Login.cpp CheckLocalKey). The UI's guest button is `MPCoreNetwork.login()` with NO arguments
  (ui/ui-vue/mods/BeamMP/shared/beammpState.js guestLogin), which posts an empty body to auth.beammp.com/userlogin.
- Guest names cannot be chosen: the server takes the player's name from BeamMP's backend (`/pkToUser` with the
  player's key, BeamMP-Server src/TNetwork.cpp Authentication; its tests show names like `guest8133569`). Login.cpp
  still has a comment `"Guest":"Name"` but the current UI never sends it; using it would be working around BeamMP's
  auth, so we do not. The name chosen in the launcher (launcher.json OnlineName) is only used in our in-game greeting;
  the panel says that the server shows the BeamMP account's name, or guest….
- Terms: BeamMP's UI sends the player to its terms page until they are accepted (localStorage tosAccepted, and
  MPConfig.acceptTos writes `tos = true` into settings/BeamMP/config.json, readable from Lua with MPConfig.getConfig()).
  The page has two boxes (Terms of Service, Multiplayer Rules) and Continue (views/BeamMPTOSView.vue proceed ->
  acceptTos, then the login page). Accepting stays the player's own click: our extension never does it. Since the fix
  below it does not join (and never logs in as a guest) before config.tos is true, even with an account logged in.
- Joining: `MPCoreNetwork.connectToServer(ip, port, name, skipModWarning)` is what Direct Connect calls. A server with
  mods makes the BeamMP Launcher ask "MODS_FOUND" (SecurityWarning in Core.cpp, NewSyncResources); the game's
  MPCoreNetwork handleModWarning (packet 'W', MPCoreNetwork.lua ~l.586) triggers the UI event
  `onBeamMPDownloadSecurityPrompt` unless skipModWarning or the game setting skipModSecurityWarning; the player's
  «accept» calls MPCoreNetwork.approveModDownload (sends `WY`), «no» rejectModDownload (`WN`). Until build 573c283 we
  passed skipModWarning = false (prompt kept); since the fix of the second test below we pass true for our own server
  only (server.wintrymichi.ch), false for any other host.
  The loading overlay of BeamMP's menu is set only by its JS connectToServer, so a join from Lua shows no overlay
  until the map loads (the download progress is not drawn): our toast says to wait.
- FAILED in the first real test (main PC, BeamNG 0.41, BeamMP mod 4.23.2, 2026-12-22): cache copy, start, auto login
  with the player's account and connectToServer all worked; the BeamMP Launcher printed «Connected!» and got the mod
  list, then waited forever. beamng.log: «Route not found: menu.beammp»; our toasts were not seen either. Causes, read
  in BeamMP v4.23.2 (tag = commit 3340273):
  1. `menu.beammp` IS the route's name (ui/ui-vue/mods/BeamMP/shared/constants.js BEAMMP_ROUTE_NAME; routes.js: path
     `/menu/beammp`, child "" named menu.beammp redirecting to menu.beammp.launcher, also tos, login, servers,
     direct...). It exists in the game's Lua router only after BeamMP's ui-vue mod ran its onLoad (index.js
     registerRoutes -> `ui_router_routeManager.registerModRoutes`), which comes AFTER the BeamMP Launcher connects to
     the game: we navigated too early, once. ui_router.navigate logs «Route not found» and raises no error, so the
     ChangeState fallback never ran. The same early moment is why the first toast was not seen.
  2. The UI listens to onBeamMPDownloadSecurityPrompt only after BeamMPMain.vue was mounted once
     (`useBeamMPState(events)` -> ensureListeners in shared/beammpState.js; index.js calls useBeamMPState() WITHOUT
     events) and draws the prompt (BeamMPModal) inside that layout. With the menu never opened the 'W' event went
     nowhere: the BeamMP Launcher waited for a WY/WN that could never come. Opening the menu by hand later does not
     bring the lost event back.
  3. We called connectToServer while the terms were not accepted (the account was logged in, and we only looked at the
     terms for a guest login).
  Fix (same day): the extension opens BeamMP's menu only once the BeamMP Launcher is connected and retries every 4 s
  (8 tries, alternating menu.beammp and menu.beammp.launcher, ChangeState when there is no ui_router; each try logged)
  until it SEES the menu mounted: BeamMPMain.vue's onMounted calls `MPConfig.getFavorites()` and nothing else calls it,
  so we wrap that function (it calls BeamMP's own and returns its result; put back when we are done). After 20 s
  without the menu a toast asks to open it by hand (More… → BeamMP). Then it waits for config.tos (toast «Accetta i
  termini di BeamMP, poi l'ingresso continua da solo», repeated every 2 min), then the login, and only then calls
  connectToServer, so the prompt has its listener and the menu is on screen. A BeamMP without MPConfig.getFavorites
  goes on 5 s after the first try (logged). Every message goes to toastrMsg (as BeamMP's own Lua does in 0.41:
  MPConfig.lua, MPModManager.lua) and to ui_message, and is logged as «message to the player». The LuaJIT tests
  model the UI (routes not registered yet, mount -> getFavorites) and fail on the old file (10 checks).
- FAILED in the second real test (main PC, BeamNG 0.41, BeamMP 4.23.2, build 573c283, 2026-12-22):
  1. Opening the menu: try 1 and 2 «Route not found», try 3 passed and our MPConfig.getFavorites wrapper said «BeamMP
     menu is open», but about 1 s later the screen was BeamNG's main menu again: the game's own move to its main menu
     after start won. getFavorites tells that BeamMPMain.vue was MOUNTED, not that it is still on screen: a false
     positive. Do not trust it (nor any "it was mounted once" signal) for visibility.
  2. Same version: it worked only because the player opened More… → BeamMP by hand to accept the terms BEFORE
     connectToServer; then "Server Mods Detected", Download & Join, mods from the cache, map in ~125 s, 1/2000.
  3. Version mismatch: connectToServer was called with the menu not on screen; when the player then opened the BeamMP
     menu by hand, the BeamMP Launcher closed the pending connection in the same second ("Terminating TCP Socket"), 3
     times out of 3; the stale prompt then gave "Connection Terminated!". Nothing was shown to the player. Cause, read in
     the sources: BeamMPMain.vue onMounted (layouts/BeamMPMain.vue l.317-328: loadFavorites, refreshConnectionState,
     then `if (state.loggedIn.value) await requestServerList()`) -> shared/beammpState.js l.480 requestServerList ->
     `MPCoreNetwork.requestServerList` (lua/ge/extensions/MPCoreNetwork.lua l.253-261) sends `B` unless
     `isMpSession` (set only by packet `L`, setMods l.278) -> BeamMP-Launcher src/Network/Core.cpp l.223-231 case 'B':
     `NetReset(); Terminate = true; TCPTerminate = true;` -> src/Network/GlobalHandler.cpp l.101-122 NetReset kills the
     game-server sockets ("Terminating TCP Socket"). So ANY server list request between `C` and `L` kills the join:
     opening the menu, its Refresh button, BeamMPCurrentServerView, and (once the menu was mounted, so its listeners
     exist) every onBeamMPLoggedIn / onBeamMPLoginState event (beammpState.js l.638-646), also the ones a later
     isLoggedIn() or autoLogin answer causes. With the prompt waiting for the player, that window is long.
  4. BeamNG's «Welcome» window (Launch, D3D12, Vulkan) appears every time the BeamMP Launcher starts the game: it starts
     `BeamNG.drive.exe` (the game's own launcher stub), not Bin64\BeamNG.drive.x64.exe (src/GameStart.cpp l.155-165).
     Arguments after `--` / `--game` go to the game (src/Options.cpp l.95-97, GameStart.cpp l.158-160, joined with
     spaces, no quoting); BeamMP has no option of its own for the dialog. Our test notes say that BeamNG.drive.exe with
     `-gfx dx12` skipped its dialog on the main PC but then failed ("There is no valid rendering device",
     docs/lezioni/test_nel_gioco_pc.md), so a renderer argument could skip it but may pick a renderer the PC cannot
     use: not done, the panel's message says to press «Launch».
  Fix (launcher 1.6.0, same day):
  - Our server: connectToServer(..., skipModWarning = true). MPCoreNetwork.handleModWarning (l.586-592) then answers
    `WY` itself and everything after it runs in Lua without any UI: `L` -> setMods/status LoadingResources (l.609),
    onUpdate polls `Ul` every 0.1 s (l.678-681), handleU -> UI.updateLoading (LoadingInfo text) and on «done»
    MPModManager.loadServerMods -> requestMap (MPModManager.lua l.108-125) -> `M` -> loadLevel -> startFreeroam, then
    runPostJoin hooks onBeamMPPostJoin (l.723-750). Nothing waits on BeamMPMain.vue (its loading overlay is set only by
    its own JS connectToServer). The panel already showed the server and its mods, and the player pressed «Gioca
    online» for it, so the prompt was redundant. Any other host keeps the prompt and needs the menu on screen.
  - From our connectToServer until `L`, our wrapper of MPCoreNetwork.requestServerList answers with BeamMP's cached
    list (sendBeamMPInfo, what BeamMP itself does in a session) and logs «BeamMP server list request held back while
    joining». The UI calls it through the table (extensionInvocation looks up `MPCoreNetwork.requestServerList` at call
    time), so the wrapper catches the menu's calls; BeamMP's own onLauncherConnected calls its local function (only
    on a reconnect of the BeamMP Launcher). Put back at `L`, at the end, on unload and before a Lua reload.
  - Progress: our wrapper of BeamMP's UI.updateLoading turns the loading text into toasts («Scarico le mod del server
    (1/2): … %» every 15 s, «Preparo le mod…», «Mod pronte: carico la mappa…», any other text as «BeamMP: <text>»);
    onBeamMPPostJoin -> «Sei nel server»; onBeamMPServerLeave during the join -> «Il collegamento al server si è
    interrotto» with the address. No `L` within 45 s of connectToServer: MPCoreNetwork.leaveServer() (BeamMP's own
    Cancel, `QS`) and one more try, then a toast with the address. The 10-minute give-up no longer applies once the
    join started (a slow 2.5 GB download).
  - Terms: still never accepted for the player. Accepted = config.tos OR the UI's localStorage tosAccepted (the UI's
    router guard uses localStorage, index.js l.168-181). Only when they are not accepted, the menu is opened and its
    VISIBILITY is checked in the page: `be:executeJS` runs a few lines that look for BeamMPMain.vue's root
    `.beammp-route` (getClientRects().length > 0) and read localStorage, and call back `magliasinaOnline.uiProbe(...)`
    through bngApi.engineLua (BeamMP uses both the same way). Every 2 s; the menu counts as open after two answers in a
    row; when it disappears within 10 s of that (the game's move to its main menu) it is opened again (3 times at
    most); after that the player who closed it is left alone and reminded by a toast every 2 min. The first probe
    answer also tells that the UI page is up: the greeting waits for it (15 s at most), so the toasts are seen.
  - The LuaJIT harness models the game's move to its main menu after our navigate, the menu mount asking for the
    server list and the BeamMP Launcher killing a pending join on `B`, the join without UI to the map, the loading
    texts, a dead join and the retry, and BeamMP leaving the server; 24 of its checks fail on the file of 573c283.
- Mods turned off: BeamMP deactivates every non-server mod only when the session's mods are loaded
  (MPModManager.loadServerMods -> checkAllMods), not at game start: our extension is loaded at start by its modScript
  and has finished (connectToServer called) before that. BeamMP leaves our mod off; the launcher turns it on in
  mods\db.json before each «Gioca online». Our zip is in mods\ (the BeamMP Launcher empties mods\multiplayer).
- One join per click: the launcher writes settings\magliasina\online_request.json (version, host, port, created as
  Unix seconds, guest, lang, player); the extension removes it as soon as it reads it (and does nothing if it cannot
  remove it), ignores it when older than 20 minutes, keeps a request being served across a Lua reload
  (onSerialize/onDeserialized) and gives up after 10 minutes of waiting with a toast that gives the address. «Gioca»
  (single player) removes a request left over.
- The Lua is tested in LuaJIT 2.1 with made-up BeamMP extensions (Online/test_online_lua.py, `pip install lupa`; also
  in launcher.yml; `python test_online_lua.py other.lua` runs the checks on another copy of the file). The next test
  in the game should check, in beamng.log (lines `magliasinaOnline`): with the terms accepted no «open BeamMP menu»
  at all, «connectToServer …, try 1 (our server: BeamMP mod prompt skipped)», «BeamMP session started after N s»,
  the toasts of the download and of the map, «joined: map loaded»; a «held back» line if the player opened BeamMP's
  menu meanwhile, and no «Terminating TCP Socket» in the BeamMP Launcher's window; with the terms not accepted
  «BeamMP menu on screen» staying, nothing joining before Continue; the next normal start does not join.

- Third in-game test (2026-12-22, build 365fbcc): new player, one click, BeamMP menu never opened, same version: on the
  server in ~2:10 (connect at 13.7 s, map loaded at 121.8 s, mods from the cache in 5 s). A different version downloads
  the server's zips at ~127 Mbit/s with % toasts. In tests close BeamNG.drive.exe too (the game's launcher stub stays
  open after a forced quit and «Gioca online» then refuses with «Close BeamNG.drive first»); a forced quit also makes the
  launcher show «BeamNG.drive closed unexpectedly» at its next start.

## Look of launcher 1.7 (2026-12-22)

- michi wanted «Online» more visible and nicer leaderboards. The first idea, a server card above the release notes,
  would have left only ~60 px of notes at the default 1000x720 (the notes area is what shrinks): the live server card
  went on the photo of the left column instead, which had empty space between the logo and «Malcantone».
- Text inside an element with a DropShadowEffect is drawn through a bitmap and loses ClearType: the new cards have no
  shadows; the dark cards use a photo (ImageBrush of Assets/hero.jpg) under a semi-transparent veil instead.
- On the dark Online card the old state colours (Green #2E7D32, Red, Muted) were unreadable: RenderOnline uses light
  ones (#4ADE80, #FF9B8F, #CFD8E3) there.
- The podium shows ranks 1-3 in the order 2, 1, 3; the table below starts at rank 4 and is hidden when the board has 3
  drivers or fewer. ShowRows/ClearBoard handle both; any new code that empties the board must call ClearBoard (the
  podium kept the old route's names otherwise).

## Recommended graphics and fast start (1.12, 2026-12-23)

- `Win32_VideoController.AdapterRAM` is 32 bit: every card with 4 GB or more says 4 GB. The real size is
  `HardwareInformation.qwMemorySize` in the driver's key under `Control\Class\{4d36e968-...}\00NN`; keys of cards no longer
  in the PC stay there, so only the names WMI lists count.
- Three processes may write `mods\db.json` (window, `--ticino-watch`, `--mods-watch`): every change goes through
  `ModsDb.Edit` (named mutex, file replaced whole). Write what must be undone (`mods_off.json`) before changing db.json.
- The .NET Framework `csc.exe` takes an argument such as `d:\a\_temp\app/g.cs` apart at the slash (CS1504, it looked for
  `d:\a\_temp\g.cs`): backslashes only. Check $LASTEXITCODE after building a made-up game: the first run went on
  without it, and the launcher then started "through Steam".
- The first rules for the recommended graphics used the numbers of v3.2 (7.2 GB of video memory at Medium); the current map,
  v3.5, uses 4.8 GB at Low in 1440p, more than a 4 GB card has. Take the numbers from the newest release notes.

## 1.14: nine languages (2026-12-23)

- `BeamMPJoin.WriteJoinRequest` wrote `lang == "en" ? "en" : "it"`: with only two languages nobody noticed, a German
  player would have read Italian in the game. Every test on a language asks "is it Italian?", else English.
- The heading font (Archivo, Latin subset) has no Polish or Cyrillic letters. WPF takes the missing ones from another
  font, letter by letter: Polish words would mix two fonts. For pl, ru and uk the resource `Heading` becomes Segoe UI,
  which needs `DynamicResource` (a `StaticResource` keeps the font of the start).
- Plurals: Polish, Russian and Ukrainian have three forms. Texts with a number are written "players: {0}", not
  "{0} players".
- The leaderboard server knows only the Italian name of a race: the launcher shows its own text by the number at the
  start of the race id (`Route.Title`).

## 1.15 and 1.16: clean-up, diary, Discord, Ticino towns (2026-12-23)

- The screenshots in all the languages found what the Italian ones hid: the title «Neuheiten» / «Nouveautés» broke in two
  lines beside the two links and the note, and a Russian checkbox was cut. A title in a DockPanel with things docked at
  its right needs `TextWrapping="NoWrap"`; look at German, French and Russian after every change to a row of texts.
- `magliasinaDiario.lua` writes only on our levels, every 10 s (place) and 60 s (totals). A step longer than 60 m in a
  quarter of a second is a reset, not kilometres. The defect key is the launcher's (`RegisterHotKey`, only while one of
  our levels is driven), not an input action of the game: the launcher writes a request file, the Lua looks for it.
- Discord: opcode and length are little-endian 4-byte integers before the JSON; it may send a ping (opcode 3) at any time
  and expects a pong (4) with the same bytes. The player does not see the button on their own status, only others do.
  BeamNG has its own status (Options, User interface): with both on the player has two.
- `NamedPipeClientStream.ReadAsync` in .NET Framework ignores a cancellation once it waits: dispose the pipe instead.
- `magliasinang://` opens only the Online panel, whatever follows: any web page can call that address.
- A Ticino zone that is not installed is a hole (ground and far view are in the zone's own zips): a town is downloaded with
  the 8 zones round it. Zones already on the disk stay in the choice, or an update would leave them behind the base.
- A made-up Discord in the build's test stopped with both sides writing: a named pipe made with the default sizes has no
  buffer, a write waits for the other side to read. The fake server reads the pong before it writes the next answer.
- 1.19: the Ticino is shown to everybody again (michi, 2026-12-24). A setting whose default must change needs a NEW name: every
  launcher.json written by 1.17.1 to 1.18.1 holds `"ShowTicino": false`, so changing the default would have changed nothing
  for them. Now `TicinoHidden`.
- With the third tab the settings button was cut or gone in French, Portuguese, Russian and Ukrainian: a DockPanel cuts its last
  children without a word. `FitTopBar` takes the word off the leaderboards when it does not fit, and the screenshots now fail when
  the bar is too wide. Look at EVERY language after adding something to that bar.
  WPF: `Measure` of a button after hiding a text deep inside gives the old width; mark every parent up to it (InvalidateMeasure) first.
- The launcher must not come out before the release it reads is complete, or the players download 50 GB of the old map.
- The Discord status follows the launcher's language (1.18.1: also the second line, «Malcantone, Tessin»; it is sent again as soon
  as the language changes). Two other statuses are not ours and stay in their own language: BeamNG's and BeamMP's.
- BeamNG's Discord status in place of ours "now and then" (michi, 2026-12-25): both programs give Discord an activity and
  Discord shows one of them as it likes. The hint "turn BeamNG's off in the game's options" was not enough. BeamNG's comes from
  `lua/ge/extensions/util/richPresence.lua` (0.41): it calls the engine's global `Discord` (`setActivity`, `clearActivity`,
  `setEnabled`, `isWorking`) and only sets an activity while `Discord.isWorking()`. Since 1.20 our diary mod calls
  `clearActivity` + `setEnabled(false)` on our levels while the launcher shows its status, then gives it back by the
  player's settings (`richPresence`, `richPresenceDiscord`). settings.json is not touched. Not covered: Discord's own
  detection of the running game (Discord's «Registered Games»), which no program can turn off, and BeamMP's status.
- The first publishing run of 1.20 hung in the new window test, after all its checks had passed: `Stop-Job` waits for a thread job that
  sits in `NamedPipeServerStream.WaitForConnection()`, forever. It had passed on the branch only by luck (the job was between two
  waits). Use `WaitForConnectionAsync()` with short waits and a stop file, and give such a step `timeout-minutes`.
- A status that never changes («In the launcher») is not sent again when Discord is closed and reopened, because the dead
  pipe is only noticed on a write: `Discord.Show` sends the same status again once a minute.
- In App.xaml.cs `MainWindow` is the application's own property (a Window), not our class: a static member needs
  `MagliasinaLauncher.MainWindow.X` (build failed, CS1061).
- A push can start more than one workflow (launcher.yml and update_test_release.yml): take the run id by the workflow's name,
  `actions/workflows/launcher.yml/runs?branch=`. The green run of the other one was once taken for the launcher's tests.
- The start points on the map (1.17): `Assets/map.png` is `web/map.svg` without names, drawn at 1800x1750 with
  `deviceScaleFactor` 2; `MapX0`, `MapY1`, `MapScale` in `MainWindow.Map.cs` are `make_map.py`'s frame. When the playable
  area changes, make both again. The places come from the level's own scene (`PlayerDropPoints/items.level.json`).

## Updates that download only what changed (1.18, 2026-12-24)

- Measured first: between two builds nearly every file of the skin zip changes (618 of 748 MB, v3.5 to nightly v3.6), but by
  few bytes (about 1 %). "Download only the changed files" would have saved almost nothing; byte differences inside the
  files do: 4.5 MB instead of 748 MB, 8.7 MB instead of 551 MB for the Ticino zone ti_0_1.
- The built zip must be the release's byte for byte (GitHub's sha256, the installer's check, going back a version). So each
  file is compressed again on the player's PC and must give the publisher's bytes: .NET Framework's `DeflateStream`
  (Optimal) gives those of Python's `zipfile` at level 6 (8,921 of 8,921 files on two Windows runners). Info-ZIP (`zip`) gives other
  bytes at every level: publish with `beamng/release/publish_zips.py` (docs/lezioni/build_e_release.md).
- The format is in the docstring of `beamng/release/zip_patch.py`; `zip_patch.py apply` is the reference the C# is compared with.
- The build's test uses the two drafts `update-test-old` and `update-test` (made by `update_test_release.yml` from
  `beamng/release/update_test.txt`): do not delete them. A draft is found only with a token.
- `ZipPatch.cs` can be tried without Windows: `mcs` (mono, C# 7: no local functions) with a small Main. The whole launcher
  only builds on the Windows runner (nuget.org's file host is blocked in the cloud).
- The Ticino: the launcher replaces a zone's zips when all of that zone are built, then `install_ticino.ps1` runs as before and finds
  them in place (its `checked.json` is written by the launcher too: `sha256|size|LastWriteTimeUtc.Ticks`).
- An update file knows the versions it was made from. Who skipped one gets the unchanged files from the disk, but the
  changed ones whole.
- Mistakes of this round: `Get-ChildItem` shows the old length of a file another program holds open, so the test never saw the
  .part grow (it reads the launcher's log now); the first Windows test started before the draft with the test zips was
  ready (it checks that now); 27 files of a good old zip were downloaded again because Info-ZIP and zlib had packed the
  same content to the same length with other bytes: the sha256 of each packed file caught it, now it is packed again.
  The pictures found the Russian progress line written over the time left: keep texts of that row under about 45 letters.

## The races of the Ticino in the tab «Cronoscalate» (1.21, 2026-12-26)

- `Assets/ticino_races.json` is a copy of `beamng/ticino/dati/races.json` (branch `ticino`): after a change in `races.py`
  copy it here and run `make_routes.py ticino` for the leaderboard, in the same commit.
- Whether the player's Ticino has a race is read from the missions in `ticino_base_1.zip`, not from a version number: launcher
  and Ticino are published apart, and a launcher that is ahead must say "comes with the next update" instead of starting nowhere.
- A race's start is a spawn point written into the game's level state (`Spawns.Apply`), which stays there: a normal «Play» of the
  Ticino clears it (`TicinoRaces.ForgetStart`).
- The Malcantone level's download goes on behind the Ticino view: its progress callback must not write into the card then.
- `git push` of several commits: `[skip ci]` counts only in the newest one.
- The window has about 450 px for a card above the footer, and a taller one pushes the news and the footer out without an error (first
  screenshots of this view: «Play» cut in half). Look at the longest state (a missing zone, in German or Russian), not only at the good one.
- The race pictures (1.22) are drawn whole in Python, photo and line together, not as a WPF line over a photo: the same picture serves
  the card and the big view. The cloud reaches no swisstopo: `race_maps.yml` fetches the photos.
- A merge of main into this branch stopped on conflicts while a script went on editing: `git merge --abort` then undid the edits of the
  files both had changed. Take single files or hunks from main (`git diff A B -- <files> | git apply -3`), and stop a chain of commands
  when the merge fails (`&&`, not `;`).
- A `Path` with `Stretch="Fill"` in a row without a height asks for its natural size: it made the race card 50 px too tall. Give the box a fixed height.

## Icons from SVG (1.23, 2026-12-28)

- An SVG path cannot be pasted into a WPF `Path` as it is when its arc flags are written without spaces (`a19.8 19.8 0 00-4.9-1.5`, as
  simple-icons does): write each flag as a number of its own first (`0 0 0 -4.9 -1.5`).
- A fourth link in the footer's link row cut the game and mods paths on the left down to dots in French, Russian and Ukrainian (a DockPanel
  gives the right side its full width first). The Discord link stands on the version's row, which has room.

## Two versions of the Ticino (1.24, 2026-12-28)

- `ticino-nightly` is what ALL players have (the name is older than the channels): an untested Ticino never goes there but on the
  pre-release `ticino-next`. `Ticino.TagFor(settings)` gives the tag; nothing else may name one.
- Both releases have the same file names. install.json is written only at the end, so a change of version stopped halfway and then turned
  back looked «installed» with zips of both builds: `Ticino.Current` also compares every zip on the disk (size, checked.json).
- The half download (`ticino_download/*.part`) had the same trap: curl would go on from the other build's bytes and fail the sha256 only
  after the whole zip. `ticino_download/tag.txt` says whose parts they are.
- `ticino-next` can be missing: the tab must then let the installed version be played and removed (the remover comes from the other release).
- 1.24.0 went out looking for `ticino-test`, a tag that an old draft of October and its workflow (ticino_test.yml, which deletes and makes that
  release again) already had: 1.24.1 only changed the name to `ticino-next`. Before agreeing on a new tag list ALL releases, drafts too (every
  page, `releases/tags/<tag>` answers 404 for a draft), and look for the name in the workflows.

## The Ticino first (1.25, 2026-12-29)

- michi, 2026-12-28: the main map of the launcher is the Ticino. The launcher opens on it, then on the map tab the player clicked last (`MapTab`).
  Most players have only the Malcantone: beside the Ticino's «Install» stands «Play the Malcantone», and nothing of the Ticino is downloaded
  without its question. New code must not take for granted that the Malcantone card is on the screen: a message goes through `Say`, an
  install started from another panel checks `StableTab` first (its card has the progress).
- What was harmless while the Ticino was the third tab: its «Install» did not look for the game (27 GB without BeamNG.drive on the PC),
  «not found on GitHub» was shown before GitHub had been asked, and without a connection there was no «Try again».
- The Ticino's release is taken from the list read at the start (`LoadTicino`): one more request at every start would have brought the
  players nearer to GitHub's 60 an hour.
- Before writing `{0}` out of a text, `Lang/check.py` compares the places in all languages: change the nine texts together.

## Where the Ticino starts (1.26, 2026-12-30)

- michi: choose the start of the Ticino in the launcher, Lugano by default. The game keeps the last start it was given (a race's, one picked in its own menu) and
  that wins over the level's: an empty choice must therefore be WRITTEN (the key taken out), or the box says Lugano and the car stands somewhere else.
- The places come from the installed base, not from a list in the launcher, and only those whose zone is on the disk: who downloaded only Locarno has no ground at
  Lugano. Without the default's zone the first sight there is becomes the start.
- `tests/ticino_spawns.zip` holds the real spawn points of the base of 2026-12-29 for the build's test; `tests/pad_zip.py` makes it as big as the release's base, or the
  tab shows «Update» instead of «Play» (`Ticino.Current` compares sizes).
- The cases of launcher.yml share the runner's folders: `Shoot 'ticino'` used `user_ticino`, the folder of the install test after it, and it held only by luck while the case
  left no zip there. Two runs were lost to «already exists»: a new file in a case's folder means a look at every step that uses the same name.
