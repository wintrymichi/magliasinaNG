# Testing in the game on the PC

In-game tests on michi's PCs: launching, cameras, screenshots, Remote Control, game settings.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Launching the game

- The monitor may be off (OLED, black window on top): run the game in a virtual KWin session, it renders on the RTX:
  `kwin_wayland --virtual --xwayland --width 2560 --height 1440 --socket wl-mng --exit-with-session <script>` with
  `SDL_VIDEODRIVER=x11` (the plain launch hung at startup with the screen off). Measure before/after in the same setup.
- Automatic in-game runs on Windows (v3.1 visual check, the main PC, 2026-10-24/25): start
  `Bin64\BeamNG.drive.x64.exe` from the game folder. `BeamNG.drive.exe` opens the launcher, and with `-gfx dx12` the
  game said "There is no valid rendering device".
- After a version update BeamNG disables every mod in `mods/db.json`, and a relaunch from Steam drops the launch
  options (`-level`, `-gfx dx11`): the game opened West Coast USA. Check both before every test.
- `startFreeroamByName(level, spawn, nil, false)` loads the level with no player car and leaves the main menu on top:
  spawn a car, then `guihooks.trigger('ChangeState', {state='play'})`.
- An unfocused game window is capped at 30 FPS (`fpsLimitBackgroundEnabled`, `fpsLimitBackground` = 30), and on the
  virtual display it is never focused: turn it off with `settings.setValue` before measuring FPS and restore
  settings.json afterwards, or every FPS number is 30.
- michi (2026-10-24): in in-game tests that do not measure FPS, cap the frame rate at 30 fps.
- Do not use the laptop (AMD iGPU, 512 MB video memory) for load tests on 0.40 (michi, 2026-10-20):
  the released v3.0 took 12-15 min to load and crashed twice "Out of VRAM" while the game converted the sign PNGs.
  0.40 clears `temp/levels/<level>` at every start, so a relaunch converts them again (no warm cache).

## Mods, files and clean-up

- An extension name `magliaso_v31` loads `lua/ge/extensions/magliaso/v31.lua` (the underscore is a folder).
  The v3.0.40 traffic runner still installed `magliaso_traffic.lua` flat and the game never ran it (2026-10-21): check
  every new runner script against this line.
- The game's sites (`city.sites.json`, `facilities.sites.json`) need an `oldId` on every spot and zone, or the level
  stops loading with a Lua error.
- Restore the player's mod zip, temp cache and remove every test file from the user folder at the end.
- A test mod in `mods/unpacked` is added to `mods/db.json` by the game by itself: after removing it, restore the
  db.json saved before the test.
- A game update can move the game's own files the level uses: 0.40 moved 73 of them from `/levels/italy/...` to
  `/assets/materials/...` and left `.link` redirects, which it follows, except for 3 (the stone wall, italy_plastic):
  missing textures everywhere (2026-10-20). Read the game log ("Failed to load", NO-MATERIAL) before guessing, then
  update `dati/game_paths_<version>.json` (finish step `game_paths`) against the installed game.
- On michi's PC the Remote Control permission check refused to move or even copy the installed mod zip out of `mods`
  ("Irreversible Local Destruction"), so the v3.0 comparison run (swap the zips) was dropped (2026-10-21). Plan a test
  that needs another version as a second install or ask michi to swap the zip himself; and the game had auto-updated
  overnight (0.40 -> 0.40.1): read the version in the log before comparing with an earlier test.

- Comparison kit (beamng/verifica/confronto_earth, 2026-12-22): kit.ps1 wrote mem.csv into `out\<map>` before the game
  had created that folder, so the step failed at once (the game started anyway). A kit that writes into a folder the
  game's Lua makes must create it itself first.
- Same kit, first scouting run: run.json written with `Set-Content -Encoding UTF8` (Windows PowerShell 5.1 adds a byte
  order mark) was not read by `jsonReadFile` (nil, defaults used: a 15-minute scout became a full run). Write files for
  the game with `[IO.File]::WriteAllText(path, text, (New-Object Text.UTF8Encoding $false))`.
- Same run: frame times measured inside a `core_jobsystem` job with `job.yield()` counted 572,687 "frames" in 8 s: a
  job is resumed many times per frame. Measure frame times in the extension's `onUpdate(dtReal)` (once per frame).
- The game's graphics preset: `settings.setState({GraphicOverallQuality = 'High'})` (what the Options page does; it
  saves settings.json and returns nil). Textures of a higher preset load fully only after a restart. DLSS on the main
  PC is DLAA (beamng.log "DLSS| feature created 2560x1440 -> 2560x1440 (scale 1.00)"), read that line for the mode.
- michi's own graphics settings on the main PC are a custom almost-all-Low mix (2026-12-22): for showcase shots ask
  which preset to use, back up `<user>\settings` and put it back at the end.

## Remote Control and moving files

- After stop_rc_session the thread's folder tools (device_list_dir, device_stage_files) never came back (2026-10-21,
  only get_device_info and the computer tools were offered, also to a fresh subagent): the test results were stuck on
  the PC. Copy what you need off the PC while you still have a route; the fallback was an RC session packing one zip
  (PowerShell + .NET) on the Desktop for michi to drag into the thread. PowerShell variable names ignore case: `$w`
  and `$W` are one variable (the first packing attempt wrote nowhere).
- A Remote Control session started from a thread reports only to that thread (@parent): forward its notes to the
  other threads yourself. `list_events`/`interrupt_session` do not reach it, and a message waits until its current
  long step ends.
- The PC's permission check (auto mode) blocked an RC session's curl download of a release zip because the order came
  from the thread, not from michi (2026-10-22): ask michi to write the download in his own words in the thread first.
  the main PC has no gh, so a DRAFT release asset cannot reach it: put test zips on the public pre-release nightly.
- On the main PC downloading code from raw.githubusercontent.com is blocked: test files (e.g. mngluci.lua) have to
  reach the PC through the thread's folder tools or the coordinator.
- Wikimedia downloads from that PC: Invoke-WebRequest gets 429; curl.exe with a descriptive User-Agent works.

## Cameras and vehicles

- `gz()` (getSurfaceHeightBelow) hits roofs: give cameras near buildings absolute heights.
- ETK 800 cockpit camera placed by hand: offset from the reference node forward -0.3, left 0.4, up 0.92 m (forward 0
  ends outside the windscreen).
- v3.1 in-game test (2026-10-24, 0.40.3, the main PC): the driver camera in 0.40 is not called `driver`:
  `core_camera.getDriverCameraNameById(vehId)` returns `occupant.FL`; set head yaw/pitch through
  `core_camera.getCameraDataById(id)['occupant.FL'].relativeYaw/relativePitch` about 2 s after teleporting (a teleport
  resets it). Asking for "driver" is why every v3.0.40 cockpit shot came out as a chase view.
- BeamNG vehicles face -Y: pass `quatFromDir(-dir, up)` to `setPositionRotation`, or the car stands backwards.
- A raycast down from 2000 m hits tree crowns and roofs: use `core_terrain.getTerrainHeight` for eye-level cameras, and
  expect eye-level cameras near buildings to end up inside walls.
- The external camera behind the car ends inside trees and buildings in about 90 of 650 shots: the static raycast
  does not see the forest's vegetation (forest items are not in the static collision it tests).

## Screenshots and videos

- A screenshot on michi's PC while he uses it took his real desktop (browser, terminal) instead of the game, because
  Windows did not bring BeamNG to the front (2026-10-20; deleted at once). Capture only the game window or the virtual
  display, never the whole screen, and check the picture shows the game before keeping it.
- Drone video ("Video drone del Malcantone", 2026-10-22): the virtual display \\.\DISPLAY5 was detached at start (michi
  re-attached it). Mid-session the main monitor went off and DISPLAY5 became the only screen, at 0,0: gdigrab with a fixed
  offset of 2560 failed ("capture area outside window area") and then captured the Claude app instead of the game.
  Compute the offset at runtime and set BeamNG topmost.
- Replays keep the time of day they were recorded at; core_environment.setTimeOfDay during playback works only with the
  replay paused. For sunset or night shots record the replay at that hour (tod 0.245 golden sunset, 0.27 dusk, 0.29
  lamps on with an orange sky, 0.5 full night, 0.85 morning) ("Video cinematico con pianoforte", 2026-10-21).
- After core_environment.setTimeOfDay, scenetree.sunsky.elevation read in the same chunk is still the old value (it
  updates on the next frame). tod 0.77 is already night-dark; the morning golden hour is at 0.80.
- The night of 25.10 the clocks go back (03:00 -> 02:00 CEST -> CET): log timestamps run backwards for an hour.
- v3.1 was published before its game test, with README captions written from cloud renders: the test (2026-10-24)
  found the hairpin caption "a straight top" false. Write captions of in-game screenshots only after the test.

## Windows PowerShell 5.1 ConvertTo-Json escapes ' < > & as \uXXXX (2026-12-22)

- The Earth comparison kit passed `settings.setState({GraphicOverallQuality = 'High'})` to the game in run.json.
  PS 5.1 `ConvertTo-Json` wrote the quotes as `\u0027`; BeamNG's Lua jsonDecode does not decode `\uXXXX` and read
  `u0027High`, so nothing was applied and no error showed. Fix: replace `\u0027 \u003c \u003e \u0026` back after
  ConvertTo-Json (kit.ps1 Write-Run), or use Lua long strings `[[High]]`. Check settings.json after a preset change.

## BeamNG.drive.x64 runs as several processes: take the biggest for RAM (2026-12-22)

- The comparison kit sampled `Get-Process BeamNG.drive.x64 | Select-Object -First 1` and got a 90 MB helper process
  for the whole run: the map's RAM was lost and needed a second measure-only run. Sort by WorkingSet64 descending
  before `-First 1` (or sum the tree), and check the first mem.csv rows before a long run.

## Measure FPS with hptimer, not dtReal (2026-12-22)

- dtReal in onUpdate is the engine's SMOOTHED frame time (hitches spread over later frames), and BeamNG.Earth's
  launcher replaces that filter in the running game (dtsmooth). FPS from dtReal hid hitches and gave Earth a flat
  100.0 fps on 5 of 12 shots. Time frames with `hptimer()` / `stopAndReset()` in onUpdate (as Earth's perfmon.lua).
