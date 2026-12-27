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

- Two versions of the level in one test (v3.6, 2026-12-24, beamng/verifica/scarpate_v36): the test zip had the file name of the public
  nightly, which can be installed too: give it a name of its own in mods, switch every other magliaso_pura* off, and print what is on
  before each start. Check the zip by its sha256, not by its name. Move the level's folder in `temp/levels` aside and put it back.
- The launcher's two small mods, magliasina_perf and magliasina_diario, were on during the first test: one offers to send its
  numbers, the other writes the drive in the player's diary. Switch them off in a test and on again after it.
- v3.5 was off in the mods BEFORE the test (left so by an earlier one): "everything as before" would have left michi without a map.
  Look at the state found, and end with the newest version on.
- The tests of one afternoon (v3.6, 2026-12-24) were planned as 45 + 25 + 45 + 30 minutes one after the other. michi: "c'è 3 ore di
  test?? sei pazzo". One session of about a quarter of an hour for each zip that may go out: some 14 pictures of the places at risk, one
  drive, one flight for the fps (`kit.ps1 run ... -Short`); say before the start how long the PC will be busy, in all, and use the
  minutes of a build for a test another thread needs.
- A run that is cut short (the game closed by hand) leaves the settings of the test: volume 0, 30 fps. The script puts them back only
  at its end; the kit now restores the saved settings when a run ends without its "done".
- PowerShell on an Italian Windows writes 15,5 with "{0:N1}" -f: a comma in a .csv. Use [cultureinfo]::InvariantCulture.
- jq programs with quotes inside do not get through PowerShell to gh.exe as written: single quotes outside, @tsv inside.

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
- A thread cannot write to the Remote Control session it started (`send_message` is refused: it receives only the owner's own words).
  So put the order of the work into the instructions: first what others wait for (mods back, "the PC is free"), then what needs
  only the disk (looking at the pictures, uploading them). On 2026-12-24 the next thread could have had the PC two minutes earlier.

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

- A car put on the nearest point of a time trial's line and set to ai "traffic" drove into a small wall and stood there for the
  whole test (2026-12-24, Pura (27, -680)). Better: put it at the start, give the AI the nodes of the map along the line
  (ai.driveUsingPath, see beamng/verifica/scarpate_v36/mngscarpate.lua), stop when it does not move for 20 s, and say so in the log.
  That way led onto a lane 2 m beside the road and 1 m lower, down to a building site, 6 s after the start (Magliaso (687, -1039)):
  take only the nodes at the height of the line (0.7 m).
- The AI car stops at the hairpin (-207, -220) between Pura and the woods (v3.6 test of 2026-12-24: from 50 km/h to nothing in 4 s, in the
  middle of its lane; docs/problemi_noti.md row 2). Two drives of that day ended before the places they were made for. A
  drive that must see a place starts a few hundred metres before it, after the hairpins, not at the start of the road.
- "STUCK" can be an arrival: the car stood 24 m before the end of the line (the AI stops at its last node), the script counted
  20 m as arrived (2026-12-24, mended in mngscarpate.lua).
- Photos do not show a step in the road: the one at (-747, 1039) came out only from the heights of the car (drive.csv) beside
  the line in plan.json. That line has a point every 20 m, so 40 cm between the two mean little by themselves. Before holding a
  release back compare the collision meshes of the old and the new version along the car's way: here both had the same 15 cm.
- `gh api ... | Out-File -Encoding utf8` in PowerShell 5.1 writes a BOM in front of a JSON or Lua file: take the base64 `content` and
  `[IO.File]::WriteAllBytes` (2026-12-24).
- One place looks right from michi's viewpoint and wrong from the next: besides the reported places take some at random (12 steep
  banks) and some from the driver's seat. Every defect left after the first test of v3.6 was found in those.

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

## Test of the complete Ticino (2026-12-24)

- `getSurfaceHeightBelow` does not see water: a camera flew under the lake of Lugano. An orbit camera in a tunnel ends in the ground.
- In 0.41 `input.event("throttle", 1)` does not move a car just created: start its engine first.
- On a streaming level move the car first and the camera with it: with the camera first, the streamer jumps to the new place while the
  car still stands at the old one, and the log looks like a fault of the map.

## Driving and picture scripts (Ticino, 2026-12-26)

- The ETK 800 holds its brakes after a teleport (`postCrashBrake` takes the jump for a crash):
  `controller.unloadControllerExternal("postCrashBrake")` in the vehicle before the drive.
- The gearbox mode is set with `setGearboxMode("realistic")`; `setGearboxBehavior` does not exist. On the automatic `shiftToGearIndex(1)`
  is P and D is index 2.
- The first BeamNG process of the list can be a child of the UI (CEF): keep the id of the process that was started (`$p.Id`).
- After a jump of the camera the motion blur spoils the picture: `PostFXMotionBlurEnabled` = false for the pictures, then as it was.
- Files of a draft release need the API address of the asset and a token; the browser address gives 404.
- Windows PowerShell 5 writes a BOM in front of `db.json` with `Out-File -Encoding utf8`: write it with
  `[IO.File]::WriteAllText(path, text, (New-Object Text.UTF8Encoding $false))`.
- **Look at the pictures of a drive yourself, not only at its numbers.** The report said "no fall, 0 jumps" for the exit of the Gotthard;
  the picture showed the car against a wall across the tunnel. The numbers had it too: speed 0 and "pushed" for the last 7 seconds.
  A drive that ends before its time is up is a fault to explain.
- Pictures (2026-12-26): move the camera only once the file of the last picture is on the disk, or every picture shows the next place; freeze the car
  (`controller.setFreeze(1)`) while taking them, it rolls away. The 30 fps cap also slows the streamer, whose work is counted per frame: after a jump the
  far ground was still missing after 30 s (sky between the trees above Bellinzona). Wait until the log says `far ground ... 0 to make` before a far view.
- Never take the road's height in a tunnel from `getSurfaceHeightBelow` from above (it finds the mountain): give the script the points of the AI road with
  their z. Freeze the car during the wait before a drive too.
- Never pipe a script that changes things into `Select-Object -First n`: PowerShell stops the script at that line (gomme_v36, 2026-12-24:
  `prep` had made no backup). `kit.ps1 run` ended twice with code 255 although all went well (cause not found): `done.txt` counts.
- `levels\magliaso_pura` in the user folder can hold files of other mods: remove only the files the test put there, never the folder.
- The launcher (MagliasinaNG.exe) installs a new version by itself when it opens, rewrites mods\db.json and deletes the magliaso_pura_* zips
  it does not know, a test zip included. 2026-12-24: michi opened it and started the game between a kit's `prep` and `run`, and played with the
  master volume at 0. Check that process too, give a test zip another name, silence the game only just before starting it, and do
  not restore an old db.json over the launcher's new one.
- Starting a Remote Control session without `folder` can land on another machine (the Linux server): always give the folder.
- A launcher that is open and idle writes nothing into mods (it installs when it opens or on a click): the kit's `-LauncherIdle` lets the
  test run beside it. Not while a new release goes out.
- A running Remote Control session takes no messages from the thread (`send_message` is refused): new work needs stop and start with new
  `instructions`. Put every step of the test and of the clean-up into the first instructions.

## Races, places and jumps by script (Ticino, 2026-12-26, version with the hand-made places)

- A mission by script: `gameplay_missions_missions.getMissionById(id)`, never the raw data of `getFilesData()`. With raw data `startWithFade` answers without
  an error, nothing starts and the log gets 10,000 lines `processUserSettings nil` (49 MB) that also slow the frames.
- After `startWithFade` the race waits for the Start button: `mgr.modules.ui:onMissionScreenButtonClicked(<main button>)`. Only then the clock runs.
- To see a finish, put the car before the next checkpoint on the ROAD: a point 15 m back in a straight line ended in a wall (101, 107) and against a tree. Take
  the line of `dati/races.json` and step back along it. The finish and the written time have not been seen yet.
- The Ticino has no AI map: `map.findClosestRoad` is nil and a camera with z = 0 looks at the level from below. Give every point its road height
  (`ai/roads.json` of the base, one JSON row a line). A free camera flight from such a point goes under the ground too: the fps of five "flights" were worthless
  (108 fps under Locarno, 51 standing on the square). Quote only the standing values.
- A spawn point's marker looks AWAY from the road's direction (cars face the marker's -Y): measure the car's own vector before calling it wrong.
- Pictures 9.5 s after a jump show plain beige walls: the far view's houses over tiles whose real houses are still in the queue. They were gone after 30 to
  60 s everywhere. Wait 60 s in a town, or it looks like a missing texture.
- The owner closed the game that the test had just started: tell them the minute it starts, not only that it is coming.
- The session on the PC takes a tapped card or a relayed message as no permission to close the owner's programs. Ask the owner to close them.
- **A route worked out from the AI roads took a lane under an arcade (Ascona, 2026-12-27)**: shortest time over all roads from drivability 0.45, so it left the street (tlm_3392, 0.8) for a
  3 m lane beside it (tlm_6404, 0.5), the car hit a pillar and the map got the blame. For a drive with a car take drivability 0.75 and more, and look at the road's name before
  calling a place broken. The script driver also has to slow down before the bends (70 km/h into a hairpin hit the wall).

### Routes and cameras of a scripted drive (2026-12-27)

- Bellinzona Nord "island in the lane" was no fault of the map: the test car drove the middle of a two-way line that ends in two
  one-way lines (`_i1`, `_j1`) round a traffic island. Follow the one that runs in your direction; on two-way lines drive on the right half.
  The position reported to the roads thread was a point of the route, not of the car: send the car's position from the log.
- "Go" on the M map seemed to leave the car 244 m under the start: a photo step had failed before and left the free camera on with
  `followCamera(true)`, so the streaming followed the camera. A kit step must put the camera back also when it fails (pcall, then restore).
- Final round of version 2: the test car hit things that are no faults of the map. A line shifted 1 m to the right scrapes pillars and kerbs in narrow
  places; a steering that cuts corners left the line by 8 m in the car park of the Palazzo dei Congressi; nodes joined by distance (2.5 m) made
  a zigzag over a traffic island at (6146, 892). Build routes from the roads' own links and log position and damage every 0.2 s: the point of the
  first damage and its distance from the line tell the map's fault from the script's.

### Filming a car with a free camera, photo against game (reel, 2026-12-27)

- The car "sank through the road" on the crest of the Verzasca dam, twice at the same place: reported as a fault of the map, and it was not. The streamer
  follows the free camera, which stood 160 m from the car, so the collision under the car went away. With the camera more than ~50 m
  from a moving car call `ticino_stream.setFocus(x, y)` with the car's place at every frame, `setFocus(nil)` at the end (cause read from the code
  and the times by the dam's thread, not yet driven with the fix).
- Filming picture by picture at 4 % speed took about an hour for 15 short clips; michi wants the screen recorded in real time (`"mode": "live"` of
  tests/game/reel). Capture the game's window, not the desktop: a full screen test had a chat window in it. In the background the game is
  held at 30 fps: keep it in front. Shots that fall under 60 fps repeat frames: film them at half speed.
- A real photo and the game from the same viewpoint: 9-24 corners seen in both (3D points from the shapes in the zone zip), least squares for place,
  direction and field of view. It lands within about 1 % of the width. Trees of the game may stand in front of the lens: go nearer on the line of
  sight and enlarge the photo as much. `core_camera.setFOV` is the vertical angle.
- Light: at time of day 0.15 the valleys lie in shade beside photos taken at noon; test three times of day on one shot first.
- Screen recording, what worked: ffmpeg `gfxcapture` on the game's window (no cursor) with hevc_nvenc; the window topmost and in front, `fpsLimitBackgroundEnabled` false,
  limit 60. BGRA into NVENC comes out as bt601 limited although tagged otherwise: convert with `in_color_matrix=bt601:in_range=tv`.
- The seconds in `out.txt` drift from the recording while zones load: find each shot's first movement in the video, one offset for all is wrong.
- Light that worked (time of day): Ponte dei Salti 0.93, Madonna del Sasso 0.04, dam, A2 and Lugano 0.08, the rest 0.15.
- `grep -c X || echo 0` prints two lines when the count is 0 and left a recorder running.
