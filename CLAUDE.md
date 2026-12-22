# Notes for Claude sessions on MagliasinaNG

Mistakes made in earlier sessions and what to do instead. Add to this list when a new one costs time.

## Building the level locally

- Mirror `.github/workflows/v3_build_test.yml` with `MAGLIASO_ROOT` etc. exported. Without the env vars,
  `config.py` falls back to Windows paths (`BEAMNG_USER = C:\Users\...`) and scripts silently find nothing
  (a mesh search returned no items until the build env was sourced).
- A full build takes about 3.5 h; `build_level.py --finish <steps>` reruns single finish steps. After a
  container restart mid-build, resume from the failed step instead of starting over.
- Never run whole-terrain analysis (full 8192x8192 arrays, the 0.5 m DTM) while a build runs: it OOM-killed
  a pool worker and deadlocked the `optimize` step. Use small windows (memmap slices) during a build.
- `pkill -f build_level.py` also matches the shell running the pkill and kills it. Use `pkill -f "[b]uild_level.py"`.
- The build rewrites files in `beamng/dati` (e.g. `ponti.json`). Run `git checkout -- beamng/dati` before
  committing, or generated data ends up in the commit.
- The cloud container idles when no turn is active: keep a foreground wait loop while a build runs
  (`timeout 590 bash -c 'until grep -qE "BUILD DONE|Traceback" LOG; do sleep 20; done'`).
- `optimize_level` used os.cpu_count() - 2 processes (14) and the OOM killer took the build and the Claude session on
  the 14 GB PC (2026-10-17): now OPT_WORKERS (default 4). Keep PATCH_WORKERS=2 and nothing else heavy meanwhile.
- `pgrep -f`/`pkill -f` with a pattern in your own command line stops your own shell: use "[r]un_build" style patterns.
  The bracket trick only helps if the plain name is nowhere else in the same command: `pkill -f "[s]core.py"; python3
  score.py` and `pkill -f "[c]ompare.py /home"; ... compare.py /home/...` killed the shell (exit 144) twice in the
  buildings thread (2026-10-23). Kill by PID (`ps aux | grep "[n]ame"` first, then `kill <pid>` in a separate call).
  `ps aux | grep "[c]ompare.py" | xargs kill` is no better: it lists the shell whose command line holds the name
  further on (a third kill). `pgrep -af "^python3 compare"` anchors on the process's own command.
- Push work often. An earlier session lost the fuel stations module because it was never pushed.

- The cloud container cannot upload release assets (uploads.github.com answered 415 through the gateway) and cannot
  dispatch a workflow that is not on the default branch (404): give a new workflow a push trigger on a stamp file of
  the branch (nightly_from_test.yml copies the draft test build to the nightly pre-release on GitHub's side).
- A force-push of a branch restarts every workflow whose push paths the branch touches: two rebases of the roofs
  branch reran roofs_pack.yml (it committed nothing new). Check `actions/runs?branch=` after a force-push.
- The cloud session cannot edit a release either (PATCH .../releases/<id>: 403 "not permitted for this session type",
  2026-10-23): a change to the nightly notes goes into beamng/nightly/v31_notes.md and reaches the release only with the
  next workflow that rewrites the notes.
- `gh release download` fails in the cloud (GraphQL blocked): download release assets through the REST API
  (`gh api .../releases/tags/<tag>`, then the asset URL with `Accept: application/octet-stream`).
- Cloud sessions cannot create, edit or delete releases or their assets (403 "not permitted for this session type",
  2026-10-23, publishing v3.1). Do it from michi's PC through Remote Control: gh is logged in on the Linux PC; on
  the main PC (Windows) install gh with winget and let michi enter the device code. A nightly becomes a release
  without re-upload: delete the old assets, rename the zip (PATCH releases/assets/<id>), `gh release edit --tag`.
  Read the asset id from the release itself: an id passed on between threads was wrong (669661675, real 669853164).
  the main PC has no winget (gh zip from github.com/cli/cli/releases, in %LOCALAPPDATA%\Programs\GitHubCLI), and the
  RC safety filter blocked `gh auth login --web` ("Create Public Surface"): michi must log in himself or say yes in the thread.
  With michi's "sì" in the thread it ran; gh is now logged in on the main PC (%LOCALAPPDATA%\Programs\GitHubCLI).
  v3.1 was published this way (2026-10-23 23:16Z): the nightly release is gone (only its git tag is left), so the next
  nightly workflow has to create the release again.
- pip can hang with no output in the cloud: run it with `timeout` and `--progress-bar off`, kill and retry.
- `git commit` during an unfinished rebase folds the new commit into the one being picked: run
  `git rebase --continue` (check `git status`) before committing anything else.

## Testing in the game on the PC

- The monitor may be off (OLED, black window on top): run the game in a virtual KWin session, it renders on the RTX:
  `kwin_wayland --virtual --xwayland --width 2560 --height 1440 --socket wl-mng --exit-with-session <script>` with
  `SDL_VIDEODRIVER=x11` (the plain launch hung at startup with the screen off). Measure before/after in the same setup.
- An extension name `magliaso_v31` loads `lua/ge/extensions/magliaso/v31.lua` (the underscore is a folder).
  The v3.0.40 traffic runner still installed `magliaso_traffic.lua` flat and the game never ran it (2026-10-21): check
  every new runner script against this line.
- `gz()` (getSurfaceHeightBelow) hits roofs: give cameras near buildings absolute heights.
- The game's sites (`city.sites.json`, `facilities.sites.json`) need an `oldId` on every spot and zone, or the level
  stops loading with a Lua error.
- Restore the player's mod zip, temp cache and remove every test file from the user folder at the end.
- A screenshot on michi's PC while he uses it took his real desktop (browser, terminal) instead of the game, because
  Windows did not bring BeamNG to the front (2026-10-20; deleted at once). Capture only the game window or the virtual
  display, never the whole screen, and check the picture shows the game before keeping it.
- A game update can move the game's own files the level uses: 0.40 moved 73 of them from `/levels/italy/...` to
  `/assets/materials/...` and left `.link` redirects, which it follows, except for 3 (the stone wall, italy_plastic):
  missing textures everywhere (2026-10-20). Read the game log ("Failed to load", NO-MATERIAL) before guessing, then
  update `dati/game_paths_<version>.json` (finish step `game_paths`) against the installed game.
- After a version update BeamNG disables every mod in `mods/db.json`, and a relaunch from Steam drops the launch
  options (`-level`, `-gfx dx11`): the game opened West Coast USA. Check both before every test.
- Do not use the laptop (AMD iGPU, 512 MB video memory) for load tests on 0.40 (michi, 2026-10-20):
  the released v3.0 took 12-15 min to load and crashed twice "Out of VRAM" while the game converted the sign PNGs.
  0.40 clears `temp/levels/<level>` at every start, so a relaunch converts them again (no warm cache).
- On michi's PC the Remote Control permission check refused to move or even copy the installed mod zip out of `mods`
  ("Irreversible Local Destruction"), so the v3.0 comparison run (swap the zips) was dropped (2026-10-21). Plan a test
  that needs another version as a second install or ask michi to swap the zip himself; and the game had auto-updated
  overnight (0.40 -> 0.40.1): read the version in the log before comparing with an earlier test.
- After stop_rc_session the thread's folder tools (device_list_dir, device_stage_files) never came back (2026-10-21,
  only get_device_info and the computer tools were offered, also to a fresh subagent): the test results were stuck on
  the PC. Copy what you need off the PC while you still have a route; the fallback was an RC session packing one zip
  (PowerShell + .NET) on the Desktop for michi to drag into the thread. PowerShell variable names ignore case: `$w`
  and `$W` are one variable (the first packing attempt wrote nowhere).
- A Remote Control session started from a thread reports only to that thread (@parent): forward its notes to the
  other threads yourself. `list_events`/`interrupt_session` do not reach it, and a message waits until its current
  long step ends.

- Never copy a zip into mods while the game is open: it mounts it at once over the active map (v3.5 test, 2026-12-22:
  RAM 24 -> 34 GB, VRAM full, the game crashed on an assert). Close the game first.

- Replays keep the time of day they were recorded at; core_environment.setTimeOfDay during playback works only with the
  replay paused. For sunset or night shots record the replay at that hour (tod 0.245 golden sunset, 0.27 dusk, 0.29
  lamps on with an orange sky, 0.5 full night, 0.85 morning) ("Video cinematico con pianoforte", 2026-10-21).
- PowerShell again: script parameters $B/$T collided with variables $b/$t (names ignore case) and the first scripts sent
  the wrong Lua to the game.
- On the main PC downloading code from raw.githubusercontent.com is blocked: test files (e.g. mngluci.lua) have to
  reach the PC through the thread's folder tools or the coordinator.
- Wikimedia downloads from that PC: Invoke-WebRequest gets 429; curl.exe with a descriptive User-Agent works.
- ETK 800 cockpit camera placed by hand: offset from the reference node forward -0.3, left 0.4, up 0.92 m (forward 0
  ends outside the windscreen).
- SendUserFile takes files under 20 MB.
- Drone video ("Video drone del Malcantone", 2026-10-22): the virtual display \\.\DISPLAY5 was detached at start (michi
  re-attached it). Mid-session the main monitor went off and DISPLAY5 became the only screen, at 0,0: gdigrab with a fixed
  offset of 2560 failed ("capture area outside window area") and then captured the Claude app instead of the game.
  Compute the offset at runtime and set BeamNG topmost.
- After core_environment.setTimeOfDay, scenetree.sunsky.elevation read in the same chunk is still the old value (it
  updates on the next frame). tod 0.77 is already night-dark; the morning golden hour is at 0.80.
- The PC's permission check (auto mode) blocked an RC session's curl download of a release zip because the order came
  from the thread, not from michi (2026-10-22): ask michi to write the download in his own words in the thread first.
  the main PC has no gh, so a DRAFT release asset cannot reach it: put test zips on the public pre-release nightly.

- v3.1 in-game test (2026-10-24, 0.40.3, the main PC): the driver camera in 0.40 is not called `driver`:
  `core_camera.getDriverCameraNameById(vehId)` returns `occupant.FL`; set head yaw/pitch through
  `core_camera.getCameraDataById(id)['occupant.FL'].relativeYaw/relativePitch` about 2 s after teleporting (a teleport
  resets it). Asking for "driver" is why every v3.0.40 cockpit shot came out as a chase view.
- BeamNG vehicles face -Y: pass `quatFromDir(-dir, up)` to `setPositionRotation`, or the car stands backwards.
- An unfocused game window is capped at 30 FPS (`fpsLimitBackgroundEnabled`, `fpsLimitBackground` = 30), and on the
  virtual display it is never focused: turn it off with `settings.setValue` before measuring FPS and restore
  settings.json afterwards, or every FPS number is 30.
- `startFreeroamByName(level, spawn, nil, false)` loads the level with no player car and leaves the main menu on top:
  spawn a car, then `guihooks.trigger('ChangeState', {state='play'})`.
- A raycast down from 2000 m hits tree crowns and roofs: use `core_terrain.getTerrainHeight` for eye-level cameras, and
  expect eye-level cameras near buildings to end up inside walls.
- PowerShell parses `"$var:text"` as a scoped variable: write `"${var}:text"`.
- v3.1 was published before its game test, with README captions written from cloud renders: the test (2026-10-24)
  found the hairpin caption "a straight top" false. Write captions of in-game screenshots only after the test.

- Automatic in-game runs on Windows (v3.1 visual check, the main PC, 2026-10-24/25): start
  `Bin64\BeamNG.drive.x64.exe` from the game folder. `BeamNG.drive.exe` opens the launcher, and with `-gfx dx12` the
  game said "There is no valid rendering device".
- `[System.Windows.Forms.Screen]::AllScreens` is cached inside a long-running PowerShell process: when the monitor went
  to standby the virtual screen moved to 0,0 and gdigrab failed for 40 minutes with the old offset. Compute the offset
  in a NEW process for every shot, and check the picture file exists after each one.
- A command started in the background by the PowerShell tool is not found by Get-CimInstance on its CommandLine: two
  shot runners ran at once and stole each other's teleports. Stop them with TaskStop and redo those points.
- PowerShell variables ignore case (again): a script parameter `[string]$Plan` was overwritten by `$plan = Import-Csv`.
- A test mod in `mods/unpacked` is added to `mods/db.json` by the game by itself: after removing it, restore the
  db.json saved before the test.
- The external camera behind the car ends inside trees and buildings in about 90 of 650 shots: the static raycast
  does not see the forest's vegetation (forest items are not in the static collision it tests).
- The night of 25.10 the clocks go back (03:00 -> 02:00 CEST -> CET): log timestamps run backwards for an hour.
- michi (2026-10-24): in in-game tests that do not measure FPS, cap the frame rate at 30 fps.

## Nightly v3.1.1 (merging the visual check, 2026-10-25)

- Nine group PRs were opened from main at once (#90-#98): three of them changed steep_skin.py (#95, #96, #97) and the
  merge had two real conflicts (the ROAD_CLAMP block, colours vs colours.ground). Run every merged finishing step on a
  `cp -al` copy of the released level before starting a 4-5 h build: islands, bare_concrete, yard_wear, steep_skin
  and steep_yards took 40 min together and caught nothing, but a crash at hour 4 costs the day.
- The release "nightly" was gone (turned into v3.1) with its tag left: `gh release create` on an existing tag keeps the
  tag's old commit. nightly_build.yml now deletes the tag first.
- steep_yards (#97) gives a road_m shape vertex colours for all its faces as soon as one yard face in it turns
  mp_hard_bank: the road meshes grew 1.15 -> 1.40 GB (+22 %) for the same triangles (the level +0.36 GB, the zip only
  +16 MB). Writing the colours only into the mp_hard_bank part would save it.
- check_level's network_holes (1,623) has no v3.1 value to compare with (the v3.1 checks were never kept): compare the
  road coverage instead (2 m cells of the roads/surfaces up faces): identical to v3.1 but 7 cells. Keep
  `nightly_reports.zip` of every release build in the repo's verifica folder from now on.
- nightly_patch.yml runs any finishing step on the nightly zip (MOD.FN): unzip, run, `find -newer marker | zip -@`,
  upload with --clobber (only a workflow can upload assets; the cloud gets 415).
- road_seams got a second part (sags, 1c09ad3) after its first version was already patched into the nightly zip. Running
  the whole step again would ramp the seams a second time (stacked ramps up to 78 cm): road_sags_step (steps=False) lifts
  the sags alone. Ask whether a step is idempotent before patching a new version of it onto a zip that has the old one.

## Known issues of the map (found in game, no GitHub issue yet: ask michi before opening one)

Found by the AI driving in lane during the piano video (v3.0.40, 2026-10-21), level coordinates:
- a street lamp on the edge of the carriageway at Pura, about (288, -892): hit twice;
- the inner guard rail of the hairpin about (-206, -220) on the Magliaso-Pura road;
- a post on a traffic island in Magliaso village, about (1111, -963);
- on the route spawn_magliaso -> spawn_pura, between nodes 10 and 14, a junction where the AI road drops 4 m from the
  lower road to the upper one: the car ends against a wall.

Found in the v3.1 game test (2026-10-24, report beamng/verifica/v3.1/ingame_test_report.md), causes not yet looked at:
- saw-tooth wall tops still on the Magliaso-Pura Cantonale (the hairpin, the cut near node 58 above Magliaso), after
  the v3.1 saw-top fix: the renders of the fix did not show them;
- missing materials `mp_island_reflector` and `mp_island_beacon` (30 errors each in beamng.log). Looked at 2026-10-25:
  NO file of the released v3.1 zip names them (every entry grepped); the bollards patch removed the beacon and its
  two materials, and the 30 errors = the 30 island tiles with poles. The game used shapes compiled from an EARLIER
  version (its .cdae cache), which is kept while it is newer than the .dae, and the patched .dae carried the date of
  the patch run. Fixed in the pipeline: the two materials stay defined (islands.materials) and package.py dates every
  zip entry at packaging time. Before an in-game test of a new zip, clear the level's compiled shapes in the user
  folder; and grep the zip itself for a material name before chasing a NO-MATERIAL in the code;
- the Via Golf underpass deck renders as a flat grey slab with no texture (fixed in railway.py, 2026-10-25, not built yet);
- grass tufts on the asphalt of the Ponte Tresa bridge at its Italian end (the bridge was widened in v3.1) (fixed in
  terrain.py, 2026-10-25, not built yet);
- large angular wall blocks beside strada_cantonale_1 near (-222, -60);
- AI traffic (#83) still broken: 13 cars queued behind the player's car parked on the Magliaso bridge, then crashed
  into the island at the roundabout exit (783, -1143), 8 of 12 damaged within 2 minutes. The island part is fixed in
  islands.island_lanes (2026-10-25, see Traffic and AI), not tested in game.

## Props and buildings placed wrong (v3.1 visual check, group 8, 2026-10-25)

- street_life kept its props off the carriageway MESH only: 432 props (156 pallets, benches, drums, skips, bags) stood
  inside the AI roads' width where a road crosses a yard, square or junction with no carriageway mesh (the yards are
  `mp_hard_asphalt`, not `mp_road_*`). Site.free now also keeps off the AI road lines (half width + LANE_CLEAR 0.1 m):
  0 left. A clear of 0.5 m threw out half the hydrants, letter boxes and mirrors, which stand on purpose 0.35-0.4 m
  beyond the carriageway edge: measure a new clearance on the roadside props before choosing it.
- props_osm put a bench of OSM on the rock face of a road cut (-3921, 2303; ground 656.4 to 661.9 m within 1 m): no
  slope test. Furniture now skips a footprint (0.8 m round) that rises more than 0.8 m. props_osm runs in the main
  build, so it cannot be rerun on a released level: check it by evaluating `props_osm.steep` on the final ground.
- Not bugs of the data, checked before changing code (keep them out of the next visual check list):
  "canopies on posts without a roof" are canopies whose roof and underside are there (render3d and the DAE): seen
  from a road 1-2 m under their eaves the slab is edge-on and only the posts and roof_details fascias show.
  "Trees on the road edge" (0304, 0321, 1040): no forest item stands within half width + 0.5 m of an AI road
  (1 on the whole map); the shots had trees between the camera and the car. Buildings "on the carriageway" are
  swissBUILDINGS3D houses at the edge of village lanes whose AI road is as wide as the lane (3,802 wall vertices
  inside the AI widths): moving houses is wrong, the AI width would be the thing to narrow. "Sunk" buildings checked
  (0341, 0403) are low sheds and houses built into the slope; telling a raised terrain from a hillside house needs the
  DTM, which the cloud cannot download.
- Render the in-game check points with render3d at the plan.csv pose (driver: eye 1.3 m; ext: 16 m back, 7 m to the
  right, 6 m up) before reading anything from a shot: the ext camera often stands in a tree or a roof.

## Tyre punctures and steps between road pieces (road_seams.py, v3.1.1)

- In BeamNG 0.40 a puncture is a tyre beam breaking (vehicle/beamstate.lua, beamBroken: `beam.wheelID` -> deflateTire):
  a sharp impact on an edge, never a ground model. Look for vertical edges the wheels can hit, not for materials.
- The "hole on the right before Pura" (michi, 2026-10-25: uphill, right side, after the third main curve) was a 22-26 cm
  step along 40 m between two asphalt pieces of road_m3_-01_-01 at about (-176,-122)..(-194,-104), just after the
  hairpin: the uphill lane's outer strip was meshed lower than the rest. The whole map had 6.2 km of such seams
  (1.1 km over 8 cm, max 30 cm), each a vertical skirt with collision. Finish step `road_seams` (after `roundabouts`)
  raises the lower piece into a ramp (12 m per m of step, 0.75-3 m) with its paint/wear/islands/pavements: 1.9 km
  left, 215 m over 8 cm (corners where three pieces meet; a second pass stacked ramps up to 78 cm, not done).
- The hole of michi's screenshot (2026-10-25: "after the two hairpins up from Magliaso, right after the ~90 degree
  curve", 545,-968) was not a seam: a yard and a dirt track join the cantonale from 1-3 m below, and the corridor's
  edge row was pulled down to them, the uphill lane's edge 0.75-0.85 m under the middle over 2 m (a ramp into a pit
  beside the guard rail). road_seams.sags lifts road-surface corners inside the AI road's lane (and the carriageway's
  own edge row, half width + 0.3 m) to the middle's height minus a crossfall, and ramps what joins from outside up to
  them. Corners in the lane are sparse (rows 1 m apart, the edge row just outside half width - 0.3): lifting only the
  lane's own corners changed nothing in the cross-sections. A height test alone also lifted the lower lane beside
  the wall above Magliaso (690,-1046) by 1.18 m: a sag must be joined to the middle without a step (_joined).
  Found by 0.5 m cross-sections of every AI road (drop at the lane edge vs the middle), not by holes in the mesh:
  the asphalt was there, only too low. Render the place from the player's screenshot pose before guessing.
- First version told the two sides of a seam by connected component: the two strips were one welded component
  (joined elsewhere) and both went up 20 cm, step kept. A corner is on the low side only if it lies behind the seam
  edge (outward normal) and more than half the step under the higher face's plane.
- patch_release.read_dae reads the g-pa array of the first geometry but the triangles of all of them: on the terrain
  skin DAEs (three LODs) it made garbage triangles up to 80 cm over the road. A scan reads only up to the first
  `</geometry>` (patch_release left as it is: rewrite_dae writes back what read_dae reads).
- Not changed, also puncture candidates (checked with a 0.1 m scan across the Magliaso-Pura route): low walls 10-30 cm
  standing up to 0.7 m inside the asphalt edge (walls.drive_free skips the cantonale and keeps walls under FREE_OVER
  0.3 m: s 247-307 at (646,-972) is a stone kerb under the guard rail, (-252,85) a slab by a lamp); the 5-6 cm skirt lip
  at every outer road edge; the 12 cm traffic islands. Real kerbs puncture too: left as they are.
- Writing DAE numbers with "%.4f" grew every array by trailing zeros: strip them (road_seams._set_z).
- Punctures on the hairpins when drifting (michi, 2026-12-21, "primo tornante della Magliasina", 630,-932 on
  strada_cantonale_i1_0_2, s about 200-230 from Magliaso): the "5-6 cm skirt lip" left above as a real kerb is not
  5-6 cm there. Cross-sections every 2 m of the nightly of 2026-12-21 (collision of every TSStatic, read from the
  .cdae with cdae.read + objects' startMeshIndex, plus the .ter): 4-13 cm at the inside of the apex, 6-18 cm at the
  outside of the exit (where the rear swings out), 20-44 cm before it on the inside, where a 1.4 m slot lies between
  the asphalt and the roadside wall. Map-wide on v3.1.2: of 1.98 M outer skirt columns 57 % have a lip of 5-10 cm,
  12 % 10-20 cm, 8 % over 20 cm. Cause: the road carve leaves the ground under the outline 10 cm lower, and
  paved_edges does not raise it within 2 m of guard rails/walls (all of a hairpin). Fix: finish step road_lips
  (after edge_blend; nightly_v34 STEPS_A last) moves the kerb band's bottom corners out so the skirt is a 24 degree
  slope down to the terrain or a lower wall cap (BURY 3 cm under it, at most 1.5 m out); 1.36 M columns, 159 s on
  the .dae level, only g-pa/g-na of the first geometry change. Sections of the first hairpin after it: 0-2 cm.
  Not tested in the game: that a 24 degree ramp no longer breaks a tyre beam is BeamNG knowledge, not measured here.
  Not idempotent: on its own output a second run sloped 72,743 more columns and RAISED some bottoms (the kerb quads
  twisted beside a moved column change the mean normal of the next column); it writes art/shapes/roads/road_lips.txt
  and skips a level that has it (tested: second run 'already run').
  Pitfalls: in the road DAEs the skirt corners are their own vertices (5 of 69,139 shared with top faces), so the top
  stays put by moving only corners lower than the column's top; group the column by plan position (2 mm), and take
  the outward side from "own paved face behind, none ahead" (the face normals' sign is not trusted). The AIRoads names
  of v3.1.2 differ from the nightly's (strada_cantonale_i1_0_* do not exist there): read the route from the nightly.

## Terrain fixes

- Terrain heights are written in several places, in this order: the road carve override (`terrain_override`,
  applied as the height under and one terrain step around every paved mesh), the posts (walls.carve_terrain +
  adjust_terrain_roadside, water.lake_bed, rivers, railway.carve_terrain), then `min(H, override)`, then the
  finish steps `unpaved` and `paved_edges` (network_mesh.block raises ground up to EMB_MAX). Fixing one of
  them repeatedly let the same teeth come back from another.
- To find which step made a spike, compare in a small window: the final `.ter` (uint16 at offset 5,
  Z0/MAXH from the terrain json), `work/terrain_heights.npy` (stage terrain), the DTM, and the override
  stored in `work/roads_state.npz` (`ov_i`, `ov_v`). Only then change code.
- The override raises terrain, not only lowers it: a pavement on top of a retaining wall raised the vertices
  one ring beyond the wall carve to pavement height (single white teeth beside the railway under Magliaso,
  about 2500 over the map). walls.carve_terrain now lowers that ring on the low side of a wall.
- Do not tell the side of a wall from a vertex's own height: the DTM smears walls into slopes. Read the
  ground a few metres out on both sides (walls.wall_side), and read beyond any vertex that may itself be raised.
- Anything that raises ground near the railway must respect its bed (railway.bed_fn, network_mesh rail caps).
- The "stretched" cut slopes beside the roads (michi, 2026-10-22, "burroni") were NOT the steep skin: the skin stopped one
  terrain square short of the road (solid = road footprint dilated by 1), and the cut face right beside the road (5-7 m
  in ONE 1.5 m square) stayed bare terrain, its colour projected from above in vertical streaks. In render3d the bare
  terrain and the skin both look like smooth grey sheets: check what a surface is by listing the meshes within a few m
  of the point and by rendering once with the skin items emptied. steep_skin.foot now runs the skin into the road
  (under its surface, ROAD_DIVE), and the faces over ROCK_DEG are rock (v3.1). The skin is round: only 5 % of it is
  steeper than 55 degrees, so a rock threshold taken from the real cuts (60-80) leaves almost no rock.
- Clamping the skin lattice under the road surface was not enough (review of 92bf0fd): the rock relief moves points
  along their normal, sideways onto the road, and clip() cuts new points in along the edges. 3,553 points stood over a
  road (645 by more than 3 cm, worst 0.60 m). Clamp the FINAL points of every material after the clips (tile_mesh),
  only up to ROAD_LIFT_MAX over the road ("near" surface: never pull the skin down to a road in a gallery below), and
  keep the relief small within 2 m of a road (RELIEF_NEAR). The report counts the points before the clamp.
- Pale yellow-green patches with sharp edges on the meadow slopes of the Magliaso-Pura road (michi, 2026-10-25, hairpin
  near (-200,-215) and below Pura near (-240,50)) were the steep skin's EARTH (t_steep_bank_b: light beige with bright moss
  blobs and roots), laid on every bank between STEEP and ROCK_DEG, also on grass slopes, not a terrain layer. Under the
  skin the terrain layer is mostly Bank (the steep vertices), which says nothing about meadow or wood: take the layer of
  the nearest non-Bank, non-paved vertex. First fix: a grass texture of the skin's own in the meadow's colour. michi: "non
  mi piace, non si deve vedere differenza": no mesh looks like the terrain with the game's GroundCover grass. Now the finish
  step skin_grass (steep_skin.py, after steep_yards) removes the skin earth on meadow ground (15 % of the skin, 41 tiles
  whole), turns the Bank vertices under it into the meadow layer beside them (so the grass grows) and drops the skin's
  bushes there; rock (> ROCK_DEG) stays. It is not idempotent (the relayered vertices make more meadow: a second run took
  another 0.4 %): run it once on a zip. michi's in-game colours matched the v3.1 skin (EARTH_MIX 0.45) with the vertex
  colours taken as sRGB multipliers: a screenshot may come from the release, not the nightly; check which first.
- Black slits under the rock cuts (michi 2026-12-22, Reddit comparison video, v3.5 nightly, climb to Pura at 490-525,-972:
  "il bosco sotto taglia tutto"): the rock of the skin hung 1.3-2.7 m over the terrain at the road edge and the terrain
  behind it, in the rock's shade, read black. Not from v3.5's loading in pieces: terrain and skin there are identical in
  the v3.4 release (top-view rasters of both, dz within 3 cm). Cause: skin_grass (v3.1.2) takes the EARTH off meadow
  banks; meadow_cut moved the kept earth corners on the cut down onto the terrain, but the ROCK's corners at the same
  places are other vertices (the skin DAE gives every corner its own index per material), and the terrain under the
  skin had been lowered by lower_under: the rock's lower edge was left in the air. Map-wide (finest level, open edges of
  earth+rock, tile borders excluded, bilinear terrain): 89,890 corners >= 0.3 m over the terrain, 4,181 over 1 m (97 %
  rock, on meadow layers beside a road), ~680 places. Finish step skin_feet (after perf_stream, on the .cdae, all levels,
  near pieces and far copies, not the _col shapes): open-edge corners more than 12 cm over the game's split go 10 cm
  under the lower split; fringe corners within 15 cm of a moved corner follow. 2 min on the whole skin. Pitfalls: the
  fringe bands' own open edges run across the middle of the rock face (a first version pulled them all to the ground:
  21k corners on 13 tiles instead of 3.5k); "lower of the two splits" as the test, not only as the target, moved 46 %
  more corners on steep squares. render pitfall: the .ter heights read from a uint16 memmap overflow when multiplied
  (the scratch viewer put the terrain at 218 m): cast to float first.
- road_obstacles (check_level) cannot run on a released folder in the cloud: it needs network.load() data in WORK. The
  steep_skin report's skin_points_over_road stands in for it for the skin.
- The green and brown "teeth" along the foot of the rock cuts (G1 of the v3.1 visual check, ~45 points, e.g. 0277 at
  2290,5649) were the SKIN, not terrain poking through it: sampled every 25 cm the terrain was under the skin
  everywhere (max 7 cm). Within ROAD_CLAMP (1.5 m) of a road the skin was clamped to split_max of the terrain + EPS
  (against the issue #15 lip), and where a road runs across the terrain grid its carve leaves the foot of a cut as a
  staircase (road level, then 2-3 m up one square further): the higher split of those squares is a row of pyramids
  one square apart, and the skin copied them. First tries that failed: blurring the normals the rock/earth line is
  told by (the teeth stayed, the narrow faces lost their rock), blurring the rock weight alone (teeth stayed: they
  were geometry). Now steep_skin.foot_line draws a line up from the TRUE road edge (a FOOT_FINE raster of the road
  surface; the terrain-vertex footprint steps across the road too) and lower_under lowers the terrain under the
  whole skin until no split of a square stands over it, the road's own vertices outside its surface included. The
  first version of that left the terrain up to 3 m over the skin 25 cm outside the road edge: the line went on down
  under every road, also where the bank falls away from the road (the skin comes up to its edge from below) and
  under the terrain under the road. Check a skin change with the dense terrain-vs-skin sampling outside the road
  surfaces (both splits, 25 cm), not only in renders. Preview harness: run steep_skin_step on a cp -al copy with
  the tile loop limited to the tiles of the view (one tile 3 min, the whole map 13-16 min).
- G1 points NOT from the skin: 0570 (2134,3110) is a ridge of 2-3 terrain vertices 2.4 m over the road at the edge of
  an embankment with no mesh over it, the same in v3.0.40 (likely a DTM wall smear of a wall the level does not
  build); 0328 and 0091 are teeth at the foot or top of walls (walls.carve_terrain lets a terrain square rise across a
  wall "as a short bank of earth at its foot", which along a diagonal wall is a saw). Not fixed in the G1 thread.
- The skin's 90,000 bushes made check_level forest_floating jump 3,751 -> 31,847 (build test v2, 2026-10-23): canopy.check
  measured items against the terrain and mp_fill only, and the skin stands up to metres over the terrain. On the v2 zip
  every bush was 8 cm into the skin (PLANT_SINK), none over it. canopy.skin_height now reads the skin as ground (one
  tile at a time: the whole skin, 20 M triangles, in one TriSurface was OOM-killed in the 15 GB container): 1,690. A
  new kind of surface things stand on must go into every check that measures "ground", not only into its own step.
- The skin DAEs grew +51 % for +25 % triangles (v2): the rock/earth split, the clip along rw = 0.5 and the per-axis
  projection add vertices (0.59 -> 0.72 per triangle), and write_dae repeats every corner index 4 times in <p> (56 % of
  a skin file). One index per corner (all inputs at offset 0, valid COLLADA) measured -42 % on 80 tiles: not applied,
  it needs a load test in the game first (it would change every mesh of the map).
- Cut slopes patchy and low-res (michi's v3.1.1 screenshot, 2026-10-25, "rendi più omogeneo e alta risoluzione"): three
  causes in steep_skin. (1) The earth texture was 512 px over 3 m with bright green moss blobs and root lines: the
  same blobs every 3 m on every bank. (2) Each face took the projection axis it is turned to: on a rock face about 45
  degrees to x and y the relief flipped the axis from one triangle to the next, a patchwork of seams. (3) The rock
  texture's mean was 150 and the earth's 205 (and yellow, 225/212/167) for the SAME vertex colour at the line where
  they meet: a 27 % brightness and hue step along it. v3.1.3: textures 2048 px over 6 m, one mean (180, the earth
  nearly grey), axes from normals averaged over 4.5 m (smooth_axes), a cut-out fringe of earth over the rock in 5
  bands that nest (one alpha texture, alphaRef per band: border), the rock's moss calmer away from the line. A
  built level gets it from the finish step skin_blend (6 min, no-op after a build; the steep yards keep the old
  texture as t_hard_bank_*). +9 % skin triangles (the fringe), FPS not measured in game.
- "Light patches and teeth" at the foot of cuts (michi, 2026-12-11, a G1 render pair of the v3.1.1 nightly, point 0277 at
  2290,5649): the green moss blobs of that render were already gone in the released v3.1.1 (skin_blend), so render the
  RELEASED zip at the pose before changing anything. What was left: (1) a row of teeth over the asphalt edge: no skin
  POINT stood over the road (all 6 cm under), but triangles with one corner under the road and two up the bank rose out
  of the asphalt at once, up to 22 cm over the lane, one lattice step apart along a road at an angle to the grid. A
  vertex check cannot see it: rasterise the skin and the road top faces (5 cm) and compare. steep_skin.clip_road cuts
  the skin along the true road edge (bisection on the road surface along each cut edge) and drops what lay under the
  road (-8 % triangles there). (2) The bank lighter and yellower than the ground (EARTH_LIFT 0.08, EARTH_MIX 0.25), a
  light grey SCREE strip (0.6 of a near-white colour) along every foot, and a sandy texture with light stones that the
  neutral mean turned blue. v3.1.4: lift 0.02, mix 0.15, the terrain colour at the skin's outer edge (EARTH_EDGE),
  scree = the earth a little greyer, a forest-earth texture. Rerunning steep_skin on a released level for a preview
  loses most rock faces (the terrain under them was already lowered and smoothed by the first run): compare against
  main's steep_skin rerun on the same copy, not against the release, for the rock.
  michi's answer to those renders: "le macchie non sono per niente naturali in gioco". The skin is a mesh with textures
  of its own (t_steep_bank/rock), the ground beside it is the terrain with the game's detail textures (Bank:
  t_forest_ground_02, ForestRock: t_dirt_rocky, 3-4 m): whatever its colour, a bank reads as a patch of another
  material. render3d cannot draw the game's textures (not in the cloud), so this can only be judged in the game: the
  test is a terrain_skin.materials.json pointing the skin at the terrain's own game textures (scarpate_morbide/test_gioco).
- render3d views of cuts were covered by big flat grey planes: the coarse far terrain (one vertex every 12 squares
  at far=2500, lowered only 1 m) spans the cut and stands over the skin inside the near region. It is not in the
  game; for views of cut slopes lower the coarse terrain (scratch monkeypatch of Renderer._terrain, cast=False).
- render3d draws every forest tree as a big cone or crown: views of slopes in woods show only trees. Render from a copy of
  the level without its `forest` folder (cp -al, then rm the folder: the hard links keep the original).
- Visual review of v3.1, group 3 ("scarpate stirate", 2026-10-25): most of the ~50 stretched cuts had NO skin at all
  (0022, 0338, 0548, 1011...): their steep vertices all lay within one or two squares of the road, inside `solid` (road
  dilated by 1), so skin_mask never seeded them and foot() only runs on from a skin that exists. 23,000 vertices over 50
  degrees near roads were bare terrain on the v3.1 zip. Before changing a texture or a threshold, check whether the face
  in the screenshot is the skin or the terrain: rasterise the near skin triangles over the terrain slope on a top-view map
  (mp_steep_bank_far parts index their own g1/g2 arrays: optimize_level.parse reads only the first geometry, so a probe
  that takes every part of a skin DAE gets triangles of 200 m). Seeding every steep vertex of the ring cost +48 % skin
  triangles; only those over STEEP_ROAD (45) and halving rock edges only over SUB_DZ 1.5 m: +11.6 % (19.4 -> 21.6 M).
  Halving edges alone did not round a face beside a road (0439): within ROAD_CLAMP the lattice was set to the terrain's
  facet and the relief capped at 12 cm, so it stayed one plane however finely cut. Now the clamp holds only the foot
  (CLAMP_HAB) and the relief may reach part of the clearance to the road edge (RELIEF_CLEAR); skin points over a road
  surface stayed 7 (none over 0.3 m) on the whole map. Each try = steep_skin on the whole released level (12 min) +
  renders (10 min): compare against a "before" run of main's steep_skin on the same copy (the step lowers the terrain
  again on a released level, so the released skin is no fair "before").
- render3d (textured) draws many road surfaces as smooth untextured grey: in the review renders a big grey sheet in front
  of the camera is the road or a yard, not a terrain slope.
- A 3x3 median "tooth" scan near the roads found 28,000 vertices, mostly in villages (yards, sidewalks): not a way to find
  a place from a screenshot. Find it from the video it came from (frames, then the road and the railway beside it).
- railway.carve_terrain kept every vertex more than CARVE_MAX (4 m) over the cutting, also one beside the bed: a lone
  vertex of the ground on top of the wall north of the line between Caslano and Ponte Tresa (-361,-2326) stood 4.1 m
  over it, and railway.build, which took the HIGHEST terrain sample across the bed, lifted the track 2.5 m onto it in a
  few metres: rails up a ramp of sleeper steps into the wall (seen in the piano video, v3.0.40; also 5 teeth at Agno
  near 2090,0). Now the carve lowers any vertex within one terrain step of the bed, and the bed sits at most LIFT
  (0.3 m) over the median of the samples. The same max sample made the 4 tracks at Ponte Tresa station climb 1 m to
  the face of the deck over them: the covered stations no longer feed the bed's smoothing. Checked in the cloud with
  TLM_EISENBAHN printed into a workflow log (swisstopo blocked here) and railway.build run on the released level
  (rebuilt "before" matched the released sleepers to the cm). render3d.Level takes the level name from the folder
  name: a copy of the level in a folder named otherwise draws none of its meshes.
- network.SKIP left out every swissTLM3D underpass (KUNSTBAUTE Unterfuehrung) with the tunnels: Via Golf (Caslano -
  Magliaso, 874,-1306) ran down into its cutting on both sides of the FLP and ended against 4-5 m of railway embankment
  (v3.0.40, 2026-10-23). The rails there are not a TLM Bruecke: the road line carries the structure. An underpass is
  kept only under a railway and under no road (network.underpasses; Caslano station's footway runs under the Via
  Cantonale too), and the lines over it become bridges there (over_underpass). In the TLM a Treppe (stairs) is not
  an underpass: filter on the exact KUNSTBAUTE value (a probe filtering "not Keine/Bruecke" listed 200 stairs).
  The first v3.1 build with it still had two faults there: the two 1 m footways kept with it took the DTM, which beside
  the road is the embankment smeared under the deck (2 m over the road, 1.2 m under the rail deck: the 9 new path
  "binario" obstacles of check_level, also in the v3.0.40.1 test build), and the survey's wing walls stood 0.4-0.9 m
  into the asphalt at the four corners (the drive-free band is a quarter of the width, and the survey has no road
  polygon in an underpass). network_surface.under_walkways puts the footways on the road + 15 cm, walls.drive_free
  frees the whole width + 0.3 m of an underpass. Not built yet (fixed after the v3.1 nightly) The wing walls of the nightly zip were
  patched in place (patch_underpass_walls.py, nightly_patch_v31.yml): only the numbers of the DAE's g-pa array
  change, so the solid stays closed and nothing else of the file moves (rewriting the 1.5 GB zip takes about 6 min).
  Pushing the walls out also showed the raised footway under the deck from the road (not patched: it needs the build).
  So the nightly v3.1 zip is NOT a plain build of its commit: compare a fresh build with it knowing the Via Golf walls
  were moved afterwards. The collision is the visible mesh ("Visible Mesh Final"), so the cars hit the moved walls. The
  patch script and its workflow are left out of the release PR to main (michi's rule, PR #49: no patch scripts there).
- A height band is not the lake: network.LakeCut cut every dtm05 cell between lake level -2 m and +0.15 m out of the
  surveyed paved polygons, and the floor of the Tresa valley below Ponte Tresa (268.6-270.5 m, lake 270.48) lost its
  yards and roads (about 1,800 4 m cells, network_holes 418 -> 1417 in the bridge thread's test build, 2026-10-21).
  Cut only the low patches that touch the surveyed lake (MU specchio_acqua), and check a lake cut by the area it removes.

## Yards, bare Concrete and river gaps (v3.1 visual review, group 5)

- The "grey-blue flat surfaces without texture" of the review (0205, 0207, 0410, 0473, 0485, 0493; two were reported as
  water planes) were no mesh at all: the terrain layer Concrete (classes edificio and bacino_idrico) where no building
  stands. terrain_colors.py measured Concrete on the open ground of those cells, which is the water of pools and basins:
  151,165,165, grey-blue, and the orthophoto base map made it bluer still. 36.6 ha of it lay bare (houses built into a
  slope, buildings missing from swissBUILDINGS3D, basins). Before calling a flat surface "water" in a screenshot, look
  for a water mesh there (level_objects/Water) and read the terrain layer: neither showed water at five of the six.
  Fixed by the finish step bare_concrete (nearest non-Concrete layer where no solid mesh touches it), a fixed Concrete
  colour in dati/terrain_colors.json (terrain_colors.FIXED) and no orthophoto base map for Concrete.
- The big yards (mp_hard_asphalt, 172 ha) had none of road_wear's dressing: it works along AI roads only. yard_wear (after
  road_wear, it needs its overlay materials) lays the blotches, dusty edges, patches and cracks on yards of 600 m2 or
  more (452 yards, +754k overlay triangles, mostly the blotch layer). Random patch angles looked scattered: lay
  rectangles along or across a yard's long axis.
- The Swiss survey stops at the border, which runs along the Tresa: where the river is all in Italy the water ended
  in a point (0391) and the bed went on dry under forest floor. rivers.osm_channels adds the channel along OSM
  waterway=river outside the survey (lowest ground of each cross-section + CHANNEL_DZ). Tested in the cloud only by
  emulation on the released level (the .ter as the DTM, the existing water as the survey): with CHANNEL_DZ 0.6 and no
  opening it also took ragged patches of the flat ground beside the Tresa below Ponte Tresa; 0.45 and an opening of
  2 cells left one small low patch. Check the build log's osm_channels / ha_osm_channels and the river near
  (-2250, -1060) in the first build with it.
- The render tool render.py of the thread was run on a `cp -al` copy; the .ter was replaced as a new file (os.remove,
  then write) so the hard-linked original stayed as it was. Cameras placed by hand at (x, y, z) without reading the
  terrain ended under the ground twice: take z from the .ter.

## Ground materials (visual review of v3.1, group G4)

- The pale grey-green banks all over the map (whole hairpins, every cut in the woods, 0456 at -3872,119) were the
  terrain skin's colour, not its rock: steep_skin.BaseColours looked a layer's colour map up as
  `t_base_<layer>_b.png`, and the twins added later (understory: ForestFloorVerge/Light, forest_mosaic: ForestRock,
  BankWood) have no such file: their vertices took a flat 0.55 grey, which EARTH_MIX made pale. Read the map from the
  level's terrain materials (baseColorBaseTex). A step that adds terrain layers must check every reader of layer names
  (BaseColours, render3d._layer_colors, groundcover lists), not only its own.
- The skin runs into the road (FOOT) and its colours are blurred over 3 squares: the light Asphalt/Concrete layer under
  the road meshes greyed the foot of every bank. The skin takes the nearest natural layer's colour (BaseColours.ground).
- With the colours right the skin was still about twice as bright as the forest floor round it (pale patches with a
  sharp edge, 0192/0509/0519): EARTH_MIX 0.45 pulled every colour towards EARTH, a light beige. Three rounds of renders
  to settle it: the terrain's brightness alone (as dark as the forest floor's macro colour, 62 sRGB, darker than the
  detail-textured terrain beside it), times 1.35 (meadow banks still pale beige: the desaturation, not the brightness,
  made the edge), then EARTH_MIX 0.25 at the terrain's luminance + EARTH_LIFT 0.08 (steep_skin.earth_colour). A full
  steep_skin rerun + renders is about 40 min in the cloud: try a tint on a few lattice colours against the ground
  colours of the review points first, and check it against the ground beside it, not alone.
- `pkill -f "[s]hots.py /home/..."` in a command that also named that path later killed the shell again (exit 144).
- The "asphalt on slopes" (0030, 0160, 0161, 0399) were survey yards (altro_rivestimento_duro) meshed on the DTM, which
  smears walls and terrace edges into slopes: 14 ha of mp_hard_asphalt at 20-60 degrees in v3.1. Finish step
  steep_yards (after steep_skin) gives yard faces over 18 degrees (32 %) the skin's earth (mp_hard_bank, same geometry);
  24 degrees missed the light ramp of 0399, mostly 10-20 degrees.
  The skirts (over 72 degrees) are left alone. Mean slopes per material lie: area per slope band is the useful probe.
- Gravel at 150 sRGB (surface_textures.BRIGHTNESS) read near white with a blue cast in the game's light (0280); now 124.
  Italy's setts and cobbles at 1.0 were the brightest thing in a meadow (0367): STONE_TINT.
- Roof colours were the orthophoto median over the roof: tree crowns over a roof made 5-14 % of the roof area green
  (0165, a shed with a "grass" roof). buildings_mesh.roof_colors drops the green pixels; a roof is never green.
- Checking these in the cloud: probe the level for terrain layers and mesh materials near a point (layer counts +
  mesh area per slope band) before guessing; render3d (no orthophoto) draws the terrain in the layer colours and the
  skin with its vertex colours, so it reproduces the pale skin. Rerunning steep_skin on a released level lowers the
  terrain under the old skin a second time (changed_max_m 4 m): fine for renders, never for a release.
- PIL `save` onto a path that is a hard link (cp -al copy) writes into the original too: remove the file first.

## Bridges

- On a bridge the survey draws the bridge (SOSF ponte_passerella), not the carriageway (LCSF strada_sentiero), so
  network.measure_width found nothing there and the deck took the nominal width of the class (3.2 / 4.5 m, decks of
  3.8 / 5.1 m) between approaches measured at 6-9 m: about 20 of the 64 road bridges of the v3.1 test build were a
  bottleneck (2026-10-23). A deck width equal to the nominal one is the sign. Now measured in the bridge polygon, or
  as wide as the narrower approach (network.widen_bridges, one width for a bridge in pieces).
- A survey bridge polygon is not always the deck: at Ponte Tresa the Swiss half is one 19.7 x 18.6 m polygon with the
  bridgehead, and the border bridge came out 18.7 m wide (a second piece, in Italy with no survey, took it over the
  chain). Its approach was no check either (the customs square measured 15 m). Polygon widths are now capped at the
  narrower approach + 2 m (network.cap_bridge_polygons) and Ponte Tresa has "width": 11 in ponti.json (supervisor's
  review, 2026-10-23). List every widened deck with old/new and approach width before handing a width change over.
- A survey deck (bridges.survey_height) was eased at its edges to the bare DTM, not to the road that joins it: the
  road surfaces (corridor, network_surface) are smoothed and differ from the DTM, steps of 0.3-0.45 m at the Magliaso
  bridge corners. Join a deck to the road mesh beside it (build_level passes the road tops as `surface`).
- The bridge thread tested in the cloud without a full build: a temporary workflow ran the downloads, network.py and
  `build_level.py roads` alone (about 35 min, the roads stage 21 min) and put the road meshes on the draft release;
  swapped into the extracted test build (roads/surfaces items + DAEs) they gave before/after renders and measures.
  First try of the road join took any road surface within 1 m: a path beside the bank pulled a deck corner 0.8 m
  down; within 0.5 m, and a surface further off is a drop (no join to the ground there either).

- Grass on the Ponte Tresa deck (v3.1 test, visual check group 6, 2026-10-25): the deck, 11 m wide since v3.1, lies on
  its Italian bank (Copernicus meadow, no survey) and paved_edges raised that ground to 5 cm under the asphalt; the
  layer stayed Grass because no_cover (no GroundCover) is made from the road carve, and the decks are not carved, only
  capped. 22 grass vertices there, 45 under all the decks. terrain.build_terrain now gives the verge twins (no cover)
  to the ground under a deck within DECK_COVER m of its slab. render3d draws no GroundCover: check grass by the layer
  under the road faces (Grass/GardenGrass vertices less than 1 m under a top face), not in a render.
- The Via Golf rail deck was a flat grey slab in the game: mp_rail_deck was a plain colour (railway.build) and its uvs
  the (x + z, y + z) of the track parts. Now Italy's m_concrete_old with box uvs, as the road decks.
- The "road ends on a raised slab" points of the visual check (0055, 0352, 0373, 0440, 0479, 0576, 0577): 124 of the
  128 km of paved outer edges more than 0.5 m over the ground were in the paved_edges keep-out (2 m of 1 m cells round
  walls, buildings, fences, guard rails, railway, water, parapets), where nothing over KEEP_OUT_LIFT is raised. Most
  of it was not a slab but a TRENCH: the road carve lowers the ground to 0.1 m under the lowest face within one
  terrain step, so beside (and under) a road that climbs into a slope it dug up to 1.7 m (0576), and near a wall it
  stayed. A first rule "raise where no wall is closer than the road + HOLD" (hold()) changed only 43,446 vertices and
  no render showed it; the second rule (pits(): ground higher than the road by PIT_UP within PIT_N steps, not under a
  road) does the work. Its first version compared with the vertex's NEW height and took the ground between the road
  and a wall as "higher ground": 327,373 vertices, also beyond retaining walls. Compare with the road height
  (block() now returns it). Together: 227,040 vertices, edges over 0.5 m 127.8 -> 49.9 km. 0448 and 0561 are flush
  (the line just ends), 0352 is the lake (water kept out), 0577's yard stands 6 m over the ground (over EMB_MAX).
  A rerun of paved_edges on a released level is no preview of a change: later steps moved things and the rerun alone
  raised 321,241 vertices. Run it twice (with and without the change) and take only the vertices that differ into
  the released terrain (about 15 min a run, PATCH_WORKERS=3). render3d cameras 9 m out from an uphill edge end up
  under the ground: put them on the road looking out. Do not truncate a log a running process still writes (nohup
  restarted on the same file left NULs and the old run's last lines in it).
- The Ponte Tresa road ends at the border on the Italian meadow (no Italian roads in the level): the deck end is flush
  with the ground (checked along the axis and 6.5 / 9 m to the sides); the "slab" of the shots is the deck's side over
  the bank. Not changed.

## Checking a finish step in the cloud container

- Rerunning a finish step on the released folder for a preview: copy it with `cp -al` (bng.LevelWriter replaces
  files with os.replace, so the hard-linked original stays as it was). steep_skin on the whole map takes 10-12 min.

- Actions artifacts and run log zips are blocked by the proxy; `get_job_logs` with return_content works, and a
  long log is saved to a file to grep. The nightly also attaches its reports to the pre-release (nightly_reports.zip).
- The released zip downloads in seconds with curl from `github.com/.../releases/download/<tag>/<zip>`; extract it
  (5.5 GB) and run the step on the folder (`bng.LevelFiles`). jsdelivr is blocked: render3d's three.module.js comes
  from the npm tarball (`registry.npmjs.org/three/-/three-0.170.0.tgz`) into `WORK`.
- swissNAMES3D is not reachable, so `places.villages()` is empty: the spawn spheres of the released level
  (village names on their main road) stood in for testing direction_signs.
- OSM ways run where the level has no road (Italy, beyond the corridors): a prop placed along an OSM road must
  first check the carriageway mesh is there (87 of 295 junction poles were in fields).
- "Off the carriageway" is not free ground: yards and squares (`mp_hard_*`) are driven on too.
- Render cameras placed along an OSM line ended inside houses; put them over the carriageway mesh, at the
  height of the mesh, and aim at the object's real position, not the planned one (it moves when it is placed).

## Bridges and survey data (v3.1, Magliasina bridge at the Magliaso roundabout)

- The cloud container cannot reach data.geo.admin.ch, geodienste.ch or Overpass (proxy 403), and cannot download
  Actions artifacts; it can download release assets. `ponte_ref.yml` fetches a swisstopo/survey window on GitHub and
  commits it; `ponte_test.yml` builds the level to a DRAFT release (not public) whose zip the session can download.
  The raw window (rif/, 6 MB of swisstopo data) is not kept in git: run ponte_ref.yml on a scratch branch to get it
  again, and delete the draft release when the test is read.
- A force-push that rebuilds a branch counts every file as changed: it started ponte_ref.yml and ponte_test.yml
  (path triggers on their stamps) and the first would have committed the raw data again. Cancel them at once
  (`gh api -X POST .../actions/runs/<id>/cancel`) or give such workflows only `workflow_dispatch`.
- A bridge drawn as a strip along the swissTLM3D line is only as wide as one carriageway: the Magliasina bridge is
  one 25 m deck carrying two roads, and the strip left the river showing through it for three versions. The
  survey (SOSF ponte_passerella) has the true outline, swissSURFACE3D the deck top (LiDAR class 17).
- Two swissTLM3D pieces of the SAME line (split at a node on the bridge) were paired as "twin decks" by
  twin_pairs (collinear, 0 m apart): the twin test does not tell a split line from two carriageways.
- swissALTI3D slopes down 1-3 m out from a bridge end (the bridge is removed and the abutment smeared): read the
  ground 1-3 m out (the highest) before calling an edge a drop or a join, or parapets stand across the road.
- The survey marks channelised stream banks as 'altro_rivestimento_duro' (hard surface): meshed as asphalt they
  were grey ramps into the river. landcover.channel_linings turns steep ones along a 'corso_acqua' into stones.
- A big grid is stored by Grid.save as `<name>.npy` + `.json` and the `.npz` is removed: checking
  `os.path.exists("dsm05.npz")` found nothing and the first test build fit no LiDAR plane (line heights only).
  Check both names, load with Grid.load("<name>.npz"), and grep the build log for what the step really used.
- Compare a test build with the last nightly by the road mesh it covers (roads/road_*.dae on a 4 m grid), not only
  by check_level counts: network_holes rose 418 -> 1417 and the cells showed two causes, the intended banks and
  network.LakeCut removing the paved yards on the Tresa valley floor (at lake level, 2026-10-21).

## Terrain spikes and roundabout notches (terrain_spikes.py, thread "Togliere le piramidi di terreno verso Curio", 2026-12-19)

- The grey "pyramids" in the meadows beside the road up to Curio (michi, v3.3) are single terrain vertices 1-3 m over
  all 8 neighbours, mostly at road edges: the steep skin covers them and copies the spike, and skin_grass keeps only its
  ROCK faces on a meadow, so a grey rock cone stands in the grass. 5,378 vertices over 0.5 m (177 over 2 m) on v3.3;
  238 of the 261 over 1 m were in v3.1.1 already, 173 in v3.0.40: they come from the build's terrain stage (root
  cause not traced). Finish step terrain_spikes (after skin_rock) lowers them (4 passes: spires of 3+ vertices leave a
  new spike after one pass), never under the lowest point of a mesh in a square not covered by up faces, moves the
  skin's vertices by the same drop (and caps the skin 15 cm over the new terrain where it dropped > 0.2 m: the skin's
  bump is wider and rounder than the terrain spike, subtracting the drop alone left two peaks) and the forest items.
- A spike test by a 3x3 grey opening alone took 202,085 vertices (ridges, wall tops): also over the SECOND highest
  neighbour. Terrain poking through road faces by a few cm (paved_edges lays ground 0-5 cm under) is everywhere: count
  only > 1 cm over a face, or every road sample is a "violation".
- The green teeth round the setts ring of the roundabouts (michi's screenshot, Magliaso): roundabouts.py removed the
  road faces under the middle by CENTROID, so faces straddling the radius went and left triangular notches past the
  ring, where the terrain (2 cm under) showed. Now a road face goes only with all three corners inside. On a built
  level the step lays a flat asphalt ring (art/shapes/roads/roundabout_fill.dae, per-5-degree road height - 1.5 cm)
  over the notches and keeps the terrain 6 cm under it (a fill only 2 cm over the terrain still showed the teeth in the
  render). 9 of the 10 roundabouts were notched (1.5-11 m2).
- render3d._pack asserted "header grew" with many arrays: the header pad is now 4096 + 16 bytes per array.
- render3d reads Collada only; for the .cdae of v3.3 a scratch monkeypatch (cdae.decode into its mesh lists) worked.
- Runtime: 4 min on the .cdae v3.3 level, 10.5 min on the .dae v3.1.2 level (rewriting ~1,000 skin DAEs); a
  `timeout 590` foreground run on the .dae level killed it in the skin phase: run it with nohup and a wait loop.

## Pavements and kerbs (sidewalks.py, v3.1)

- Up to the v3.1 test zip every pavement (mp_sidewalk) was meshed flush with the road (dz 0 on the shared edges): no
  kerb anywhere. The finish step `sidewalks` raises them on the built level (works on a folder, so a zip can be patched).
- The AI roads are as wide as the carriageway: "no kerb within the AI road's half width" lowered 94 % of the kerbs
  (the kerb IS the AI road's edge). Only the part more than 1.25 m inside the half width stays flush (AI_CLEAR).
- A yard (mp_hard_*) next to a pavement is not always an entrance: the survey draws a garden wall as a line between
  the two areas, so check the walls and fences along the edge before lowering the kerb (barriers()).
- Merged pipeline shapes have their position at the tile middle with z 0: lifting objects by the ground under their
  position would lift a whole tile. Skip objects whose position z is 0.
- numpy 2: np.cross of 2D vectors raises ValueError; write the 2D cross product out.
- Parking spots (city.sites.json) can reach over a pavement: a car spawned on a raised kerb jumps. The build keeps the
  pavement flush under them; the nightly patched before that had its 8 spots removed (patch_parking_kerbs.py).
- Props merged per tile (delineators, direction signs, OSM furniture) are not moved by changing an item position: lift
  each connected piece of the DAE whose feet stood on the pavement (sidewalks.py, merged_pieces_raised).
- sidewalks.py is not idempotent: on a zip that already has roads/sidewalks it finds no pavement in roads/surfaces.
  A follow-up to a patched zip needs its own small patch, not the step again.
- Roundabouts (roundabouts.py): the survey draws the setts round the middle as an island (islands.py raised it and put
  a keep-right sign on it), leaves asphalt under part of the middle, and the terrain makes a mound there; a green top
  on a plane cut through both. The middle reaches out to that island ring, the road faces under it go, and the top
  never goes under the highest terrain vertex round each point. The mean of an OSM ring arc is off-centre: use the
  box of the joined ways.
- Mapillary photos and orthophoto crops for a few points: luoghi_ref.yml commits them to beamng/verifica/luoghi/ref on
  the thread branch (a check only: never merge that folder; the photos are CC BY-SA).

## Bus stop paint (stop_paint.py, v3.1)

- The road paint is laid by rules (markings_rules.py, v3.0), not traced: anything the rules do not know is missing
  everywhere. Bus stop paint (yellow zigzags, BUS) was on 17 of 265 Swiss stops. stop_paint.py lays it from the
  orthophoto. The v2 trace had them only in pieces: network_markings' 2x2 opening breaks lines 1-2 cells wide, and
  faded yellow (saturation 26-50 in a 10 cm cell) fails its S>45 test. Measure thin paint against the ground round it
  (median of R+G-2B over 3 m) and join pieces before classifying. A join wider than 3 cells merged the bars of every
  crossing into one blob (156 -> 61 crossings).
- A yellow car, a flower bed and the yellow van of a bus yard read like letters or bars: drop marks with dark cells round
  them (windows, leaves), crossings need 3 parallel bars, and paint must lie on the asphalt faces of roads/surfaces
  (whitelist the materials: the up faces of mp_road_wall are wall tops). Paint "off the road" far east (x > 4000) is
  outside the level's network: OSM covers more than the map.
- The v3.1 stop paint still laid every traced shape it could not name (G9 of the v3.1 visual check, 2026-10-25): BUS
  letters and crosses of a faded bus yard came out as yellow blobs, a star and L shapes (Caslano station), a yellow bus
  front and a motorcyclist's jacket in the lane passed the "mark" test, a sunlit shade edge on a mountain road became a
  5 m yellow bar across the lane, the corners of bay frames passed as zigzags (Ln >= 4 m, low fill: an L has both), and
  the real zigzags were their traced outline widened, a thick wavy band. Now marks are not laid, a zigzag must swing
  left and right 3 times with 1 m legs and is redrawn straight from its centre line, and strips need 2 m and a zigzag
  or crossing within 15 m: 626 pieces laid -> 107 on the v3.1 zip. Look at a traced class over the photo crops
  (overlay of the polygons on luoghi/gialli, kept on claude/project-thread-bpnv3b) before laying it, not only at counts.
- islands.py (v3.0) put a short white beacon with a yellow reflector beside every keep-right pole: no island of the
  area has one, the photos show the pole's foot in a black and yellow sleeve (155 poles). Check a street object's look
  against a photo of the area before modelling it from a norm or from memory.
- Game views at a Mapillary photo's pose: the pose is off by metres and the nearest AI road can be a side road or a
  yard, so a camera at "AI node z + 1.45 m" stood on a parking lot higher than the road and saw nothing of a roundabout.
  Snap to the road the photo looks along and take the height of the asphalt faces under it.
- render3d skipped every merged shape whose position (the corner of its 384 m chunk) was over 300 m from a small view:
  whole blocks of Agno came out without buildings and looked like a level bug. The margin is now 560 m.
- luoghi_ref read only one orthophoto tile: crops near a 1 km tile edge came out half white. It now mosaics every tile
  the crop touches.
- Bus shelters (bus_shelters.py): "the edge of the asphalt" was found on parking.Ground.S, which holds every paved
  surface (yards, pavements): where a yard joined the road no edge was found and the shelter stood at the AI lane's
  half width + 0.5 m, on the carriageway (6 of the 36 v3.0 shelters, one on a roof). Read the edge on the mp_road_*
  faces only. The shelter (Italy's model) is not in the cloud and render3d draws nothing there: check placements
  by drawing the footprints on the orthophoto crops (luoghi/gialli has 60 m crops of every bus stop). The step took
  33 min because the edge scan asked TriSurface.height one point at a time: one call for the 32 offsets, 5 min.

## Meshes

- The FLP track showed as a brown zigzag in michi's video beside the cantonale (2026-10-22): the geometry is straight
  (no rail triangle wider than 30 cm in the v3.0.40 zip, rails straight in plan); the sleepers stood 16 cm out of a flat
  bed and low sun threw the rails' shadow in steps. railway.CRIB brings the ballast up to 4 cm under the sleeper tops.
  Not seen in the game yet (PC unavailable that night).
- Floating roofs left in the v3.1 test build (2026-10-22): the 5 check_level counted were all swissBUILDINGS3D
  `Flugdach` records (station canopies at Magliaso and Caslano, the fuel station forecourt, Sessa): the survey gives
  them "walls" that are only the 10 cm edges of the slab, so `len(walls) > 0` made buildings_mesh treat them as houses
  and canopy() never gave them posts. Do not tell a roof without walls by an empty wall list: look at how far its walls
  reach under the eaves. The check could not see the other kind at all: a house's own roof reaching metres out over a
  porch or lean-to with nothing under it (the house's walls touch the roof outline). Finish step roof_posts finds both
  on the built level (roof plan minus what tall faces hold) and adds posts. A detector that tests only the outline of
  a roof flags every normal eave (0.6-1.5 m): measure the overhang from the walls, not from the outline. Facade
  plaster between windows is made of faces under 0.8 m high: a "tall faces hold the roof" test with 0.8 m missed such
  walls and stood a post along a facade (TALL 0.35 m, above the 0.27 m fascias of roof_details).
  The first runs also doubled the posts of buildings_mesh's canopies (a wide canopy left free strips between its own
  posts): roof_posts now skips every roof that has a post already, told by the post vertex colour (post_color).
  roof_posts was first put right after roof_details, before fuel_stations: its posts would have counted as walls under
  the survey canopy fuel_stations replaces. Anything new that stands on the ground goes before parking/street_life
  (they keep off the building meshes) and after the steps that cut or replace building pieces.
  Keeping posts off the carriageway MESH was not enough: build test v2 had 3 new 'edificio' obstacles (road 43 -> 44,
  paths 172 -> 174), posts under porches and yard roofs where a road or path runs with no mesh of its own (check_level
  drives the swissTLM3D line with its width). roof_posts now also keeps off the AI roads with their width and the OSM
  highways (1 m round): anything placed on the ground must test the lines, not only the meshes.

- Roofs were a sheet with no thickness and plain folds at the ridges; tegole/metal textures of 2 m with thin, low-contrast
  lines read as one grey surface from 30 m (michi 2026-10-22, lake-shore house in the cinematic video). v3.1: finish step
  `roof_details` (rim with tile heads and fascia, ridge caps; after house_details/house_extras, which read the bare
  roofs) and new 4 m textures for coppi, tegole and metal. Costs: +931k triangles on 2.61M of the buildings (+36 %).
  A first draft of the tile colours divided the blue by the "redder" factor: blue tiles. Changing ROOF_TILE changes
  the roof UVs only in a full build: to preview new textures on a released level, scale the roof UVs too, or the
  tiles come out at half or double size. The many plain grey roofs of houses are `metal` (facades.roof_kind: grey
  orthophoto, slope < 25 degrees), not tegole: check which kind a roof is before changing a texture for it.
- Floating roofs (v3.1): 620 roofs of swissBUILDINGS3D have no walls at all (canopies, covered parkings, boat houses,
  platform roofs; OBJEKTART says "Gebaeude Einzelhaus", only 5 are "Flugdach"), so a kind filter finds none of
  them. 3490 more records are roofs alone too, but their house's walls are a separate record under them: tell them
  apart by the roof plan over the ground plans of buildings with walls (buildings_mesh.canopies), never by
  `len(walls) == 0` alone, or every such house gets posts and a slab.
- Finding them in a built level: union the roof faces per tile and look for faces of other materials near the
  outline that reach down from the eaves (check_level.floating_roofs). Counting "wall feet above the terrain" per
  vertex column gave only noise (chimneys, upper storeys, plinth decals): drop that approach.
- Posts are not right for every roof without walls: the cadastral survey says which are open (SOSF riparo,
  altra_parte_di_edificio: posts) and which are houses (LCSF edificio: walls along it). The unknown ones got walls
  under the roof at first, which turned a roof 12 m over a railway yard into a box across the tracks: walls only up
  to eaves SHED_EAVE m high (buildings_mesh.close_roofs). A pack made without missing_buildings.py counts 912
  instead of 620, because the survey's buildings it adds stand under 292 of these roofs: test against the built level.
- Roofs see-through from below (michi 2026-12-19, v3.3, free camera under an eave: only the roof_details rim boards
  against the sky, "certi anche da sopra"): every roof material was one-sided, and buildings_mesh.soffits closes only
  the roof plan outside the survey's FLOOR, which on many houses reaches out to the eaves of the long sides (soffits on
  the gable ends only). Measured on the v3.3 zip at the highest detail (roof plan over no down-facing face, outside the
  rings of walls): ~2,800 spots, ~45,000 m2. Roofs facing down: only ~130 m2 not paired with an up face, so the
  "from above" report is not flipped roofs in the building tiles. Fix: finish step roofs_two_sided (last in FINISH,
  materials only, idempotent: doubleSided + invertBackFaceNormals on bld_roof_* and the hand-made sites' roof/tile
  materials, mp_roofbox excluded) and soffits() cuts the floor to the hull of the walls (next full build only, the cloud
  has no buildings.pkl). Analysis pitfalls: cv2.fillPoly with a LIST of polygons fills them as one even-odd shape, so
  overlapping LODs or faces cancel (the first count said 0.5 %): fill triangle by triangle (fillConvexPoly). A .cdae
  holds every detail level of every object: take mesh startMeshIndex + level from the objects vector, not all meshes.
  render3d reads only .dae; for a v3.3 (.cdae) view, read the triangles with cdae.read/mesh_arrays (winding reversed).
- An attempt to add posts under roofs that overhang their walls by more than 1.8 m (issue #13) found 1260 roofs,
  mostly garage decks at ground level and canopies merged into a house's roof: not done, #13 stays open.
- render3d.Renderer resolves the shapes by the level folder's name: a test copy of a level must be called
  `magliaso_pura` (a copy named otherwise renders terrain only). Use `cp -al` (hard links) and replace the files you
  change by new files, so the original level is not touched.
- The cloud container cannot reach swisstopo: data packs come from a workflow that commits them to the branch
  (roofs_pack.yml, landmarks.yml). prepare_work.py crashed on the folder dati/far_imposters (fixed: folders skipped).

- Check winding/orientation when placing text or UVs along an outline: the fuel station fascia text was
  mirrored on outlines that ran the other way.

- BeamNG 0.40 draws a forest shape's imposters as opaque squares (white or dark grey, from one far tree in ten to the
  whole slope, for the rest of the session) when it bakes them itself during the session: shape newer than its cached
  imposter (every new build) or an empty cache. In v3.0 and the first nightlies (2026-10-20). The baked files are
  byte-identical to good ones: only the in-session bake and hot reload break. The game's own trees ship
  `<shape>.dae.imposter.dds`, `.imposter_normals.dds` and `.dae.asset.json` and are never baked; far_trees.prebaked
  does the same from dati/far_imposters (baked by the game, md5 of the DAE in baked.json): no bake, no squares.
  A test with a warm cache shows nothing wrong: delete `temp/levels/<level>/art/shapes/trees/far_*` first.
  The imposters fit only the DAE they were baked from: when a far model changes, far_trees prints "no imposter of ..."
  and check_level `far_models_without_imposters` goes over 0. Then bake them again in the game (empty cache, load,
  copy the two DDS of each model from temp) into dati/far_imposters and update the md5 in baked.json.
  Nightly #2 was patched in place (nightly_patch.yml), not built with them: the nightlies from #3 carry them from the build.
  dati/far_imposters is the first folder in dati: prepare_work.py shutil.copy'd every entry of dati and a fresh build
  failed at its first step (IsADirectoryError, found by "Tetti fluttuanti"). It now skips folders; far_trees reads
  them from dati itself. A new folder in dati needs the same: check that prepare_work and package skip or read it.
- Black squares instead of palm leaves (michi's v3.3 screenshot, 2026-12-19): BeamNG's 1.5 materials take an
  alpha-tested material's opacity from `opacityMap` ONLY; the alpha of `baseColorMap` is ignored (the game kept it:
  the cached palm_leaf_b.color.dds was BC7 with the right alpha, and the material had alphaTest/alphaRef). palms.py
  (v2.4) and every hand-made building step of v3.2/v3.3 (atlases with letters, rails, fronds, leaves), house_extras'
  flower boxes (mp_plants) and shopfronts' plants put the alpha in the colour PNG only: 27 materials, whole quads drawn
  (palm fans black, Gardenia fronds as green discs). Found by listing every alphaTest material of the zip with and
  without opacityMap: all the ones known to work had one. render3d drew the colour alpha, so no cloud render ever
  showed it; it now draws a level colour map without opacityMap opaque, as the game (render3d.GAME_ALPHA), and
  forest items are proxies there anyway (the palm itself is not drawn: render its DAE on its own). Finish step
  opacity_maps (before ambient_sounds) writes `<tex>_o.data.png` from the alpha and bleeds the colour into the clear
  pixels of maps only cut-outs use; idempotent, patches any zip. A new cut-out material must name an opacityMap.
  michi then asked for BeamNG's own palms instead of ours ("usa quelle di BeamNG"): v2.4 said "the vanilla tree models
  have none", which was wrong: Italy has fanpalm_short/slim/tall and italy_palm_1(_short) (10-19 m, with LODs, trunk
  collision and shipped imposters), WCUSA and Jungle Rock Island have more. List the game's level zips (`unzip -l
  content/levels/*.zip | grep -i <name>`) before drawing a model of our own. palms.py now places Italy's fan palms (at
  least SCALE_MIN 0.42: the measured palms are 3-9 m); finish step vanilla_palms converts a built level (the 506 drawn
  palms, and the Albergo Gardenia's 6 mesh palms, whose .cdae triangles stay but whose two materials get a clear
  opacity map). Importing gardenia_caslano pulls cv2 and rasterio (shopfronts -> lamps -> geo).
  Also seen: `mp_flp_cut` is defined by both agno_flp and stazioni_flp with different atlases (names are global:
  one station draws the other's atlas). Not fixed here.
- Translucent overlay materials need `"translucentZWrite": true` (as Italy has them): without it the game draws
  them in a pass that takes no shadows, and they glow under cars and trees (road wear, 2026-10-18). DecalRoads
  draw on the road meshes only with `overObjects` set, and they do not fix that by themselves.
- With `translucentZWrite` the overlay layers of one mesh must be drawn lowest first: a higher layer drawn first hides
  a lower one drawn after it (road wear, 2026-10-20). And a band laid over the road with only 3 rows across lets the
  road's crown and crests poke through it (holes in the wear): rows at most 2 m apart, lifted where the asphalt is
  too close (road_wear.clear_of).
- The game draws one side of a face, so any gap in a mesh is a hole you see through. The roadside walls
  (walls.build_roadside) were only a face and a 1.75 m cap: where a run ended one saw under the cap into the bank
  (issue #76, 2026-10-20). Close every solid: back and end faces (walls.roadside_shut).
- walls.wall_feet_step took "a vertex lower than another at the same x, y" for a foot: where two wall pieces of
  different heights meet, or the two faces of a thin wall touch, it pulled the lower TOP corners to the ground
  (5,831 notches in v3.0). Vertices of `*_top` triangles are never feet. A first fix (measure "wall on a bridge"
  from the highest terrain vertex) raised the notches to 7,986 before that exclusion: after moving vertices,
  check which triangles (top or side) they belong to.
- A road can stand metres over the terrain carved under it: wall feet measured only against the terrain hung over
  the asphalt (slots up to 60 cm). The road surface within 1 m is the ground too (wall_feet_step, FOOT_ROAD).
- Counting holes: an edge of only one triangle over the ground is a hole unless another face closes it. Weld all
  the wall shapes together and look across the edge in its triangle's plane, under a top's edge and behind a
  side's edge (check_level.wall_holes). A test only "15 cm under the edge" counted the edge's own quad as cover.
  Weld by distance (cKDTree pairs), not by rounding to a 5 mm grid: rounding split corners 1 mm apart across a grid
  line. The edge's own triangle is the one with all three of its corners: skipping every triangle that touched one
  end skipped a face doubled along another's side (10 m counted). Not holes, nothing to see: triangles of no width
  (slivers left by the `difference` cuts of wall_footprints), faces back to back, edges lying in other faces (T
  joints). With these the 56 m of the first v3.0.40 nightly were 8.5 m of cm cracks.
- Two walls side by side a few cm apart (the two lines the survey draws for one wall, left unjoined by
  walls.paired_lines; pillar notches) show a dark groove from above that the hole check cannot see (no open edge):
  1,100 gaps, 8.6 km in v3.0 and the first v3.0.40 nightly. walls.wall_gaps_step lays a lid on every gap narrower
  than 25 cm between the tops. Measure the rise across the gap per lid triangle: over the whole gap it skipped the
  walls climbing with the road (4.8 km left). A CDT of the outline joins three corners in a line into a mm-thin
  triangle that stands up as a fin (open edges): flip it with its neighbour (walls._no_slivers). Why paired_lines
  leaves these pairs is not known; one suspect is `ga.intersects(gb)` (lines that touch are never paired). Not
  changed: the AV survey is blocked in the cloud, so it could not be tested.
- A released zip can be checked in the cloud without a build: unzip the parts a finish step reads and run it on that
  folder (bng.LevelFiles takes a folder). pip install shapely pyproj rasterio opencv-python-headless playwright;
  render3d needs three.js from `npm pack three@0.170.0` (set render3d.THREE). Cameras placed by guess ended
  inside meshes: put them on a road vertex beside the target, at eye height, looking at it. The merged shapes
  (walls_m3_*) have their position at a corner of a 384 m chunk: a scratch script that read the shapes within
  200 m of a point missed the walls there.

## Undergrowth (understory.understory_step, groundcover.UNDERSTORY_COVERS)

- ECA's `lush_ferns_*` (art/shapes/groundcover) use the material `forest_vegetation`, which East Coast USA itself
  does not define (Cliff and driver_training do): a material lookup in the model's own level found nothing. The
  definitions of the undergrowth models are in dati/understory_materials.json (taken from the game, 2026-10-22).
- An edge band measured from "any other layer" made the whole wood outside the area a light-green speckle: the land
  cover leaves specks of meadow inside the forest. Openings under 400 m2 are no edge (SPECK_M2).
- The trees' crown radius from the model's bounding box (asset_bounds) is wider than the leaves (median 7.3 m): with
  it no forest floor was ever in a gap (0.03 %). The gap test uses the distance to the nearest trunk instead.
- A GroundCover places shapes upright on the ground, not along the slope: a 10 m fallen tree on a 30 deg slope hangs
  5 m in the air. The first limits (9 and 14 deg) still lifted an end 0.7-0.8 m (supervisor review): 4 deg for
  tree_beech_dead_b, 6 deg for _a.
- A GroundCover takes at most 8 Types (Torque3D MAX_COVERTYPES; every GroundCover of the game's levels has at most 8).
  The first version had 16, 34 and 18 in one object each: if the cap holds only the first 8 (all shade rows) would
  have stayed and the light zone would have had nothing (supervisor review, 2026-10-22). Now one GroundCover per
  layer, at most 8 Types each, which also stops one layer's types thinning another's (groundcover.density).
- GroundCover plants have no collision: stumps and 1.5 m stones near a road are drive-through ghosts. Keep them in the
  shade; in the light only small stones, and every model's reach checked against its box (check_light_reach).
- A finishing step can only be tried on a released level after undoing what the step itself added: the released
  .ter already has the verge twins and understory_step refuses it. Map the Verge layers back and drop their names
  from the .ter tail, terrain.json and terrain materials (done for the v3.1 test, 85 s for the step).

## Forest floor (understory, forest_mosaic)

- `understory.face_cells` over the terrain skin (`level_objects/terrain_skin`, 3.9 GB of DAE, ~20 M triangles) ran more
  than 30 min without finishing in the cloud; the SOLID groups alone take about 2 min. The skin's triangles are about a
  terrain square: rasterise its vertices (forest_mosaic.skin_cells, 23 s).
- understory.py imports trees.py, which needs scikit-image: a patch workflow that imports understory must install it.
- The shade rows of the undergrowth hold 10 m fallen beeches and 4 m clumps: understory kept the shade EDGE_M (10 m)
  from every edge. Narrowing the edge to 3 m along roads under the crowns (forest_mosaic) first put the shade 3 m from
  the asphalt; within SHADE_CLEAR_M of a solid mesh there is now only light (reach-checked models) or bare litter.
- A steep bank (Bank layer, >40 deg) is not an opening of the wood: counted as one, the cut slopes made every road in
  the wood look like a meadow edge (wide light bands). Thresholding one smooth noise field gives round blobs with
  smooth outlines: add a finer octave (forest_mosaic._field).
- The terrain skin is not in understory.SOLID, so the undergrowth (and at first the mosaic's woodland grass and outcrop
  stones of 2 m) stood on the forest layers under the skin of the road shoulders, through it beside the asphalt; the
  integrator saw it in a render of this thread (2026-10-23). The skin is ground of its own: no forest layer under it or
  within two squares (forest_mosaic: the verge twins there), outcrops ROCK_CLEAR_M and bank stones BANK_CLEAR squares
  from it and every solid. Check every new GroundCover against the road AND the skin footprint in a render.
- `/usr/bin/time` is not installed in the cloud container (a background run died at once): use resource.getrusage.
- "No grass in the wood" (michi, 2026-10-25, v3.1.1): v3.1 had grass only on the light twins; the shade had none, and
  the verge twins were both "near a mesh" and the mosaic's bare litter, so 75 % of the wood floor 5-10 m from an AI
  road and 50 % at 25-40 m had no plant at all. Measure the layer shares by distance to the AI roads (what the car
  sees) before tuning a cover's density. Now the litter twins (forest_mosaic.LITTER, +2 terrain layers) take the
  bare litter more than two squares from any mesh or skin, and SHADE_GRASS/LITTER_GRASS put grass there; finish step
  forest_grass does it on a level of v3.1. The ground right beside most woodland roads is the terrain skin (a mesh):
  no GroundCover can green it, only its own bushes. The first density (1 tuft per m2 in the shade) looked bare in
  the renders: 2 now. The renders draw each billboard as a 6-blade tuft, thinner than the game's textures: judge the
  density in the game.

## Data from the cloud sessions

- swisstopo (data.geo.admin.ch, api3), Overpass and the BFS register (public.madd.bfs.admin.ch) are blocked from the
  cloud container (proxy 403). Compute anything that needs them in a small GitHub workflow that commits its result
  to the branch (strade_extra.yml, paesi_interi.yml), and test the code locally with stand-in inputs first.
- Growing the area (area.py) changes what the pinned extracts in beamng/dati must cover: re-pinning them pulls newer
  data for the whole map. Add only what is new (download_gwr.py --add) and check the OSM extract's bbox.
  It also leaves the README/website map (web/map.svg) stale: v3.0.40 grew to 58.6 km2 and the map still showed
  56 km2 without Caslano until v3.1 (michi noticed). Rerun `python web/tools/make_map.py` (needs shapely, pyproj).
- `osm_area.json.gz` is Overpass `out geom`: a way's points are in its own `geometry`, the `node` elements are only
  tagged nodes, and the `bbox` is the nodes' bbox. Looking ways up through node elements found none near a Caslano
  slipway and the integrator wrongly reported Caslano missing from the extract (2026-10-20).
- Overpass answered 502/504 from GitHub runners to every query on 2026-10-20, even 1 km boxes, for hours: read OSM
  from the Geofabrik extract with osmium instead (download_osm.py --add).

## Asphalt age from the photos (road_age.py, asphalt_survey.py, v3.1)

- In the 2024 SWISSIMAGE the shadows of trees are 0.15-0.4 of the asphalt and new asphalt is about 0.6 of old: shadow
  masks relative to a road's own median failed on roads that lie wholly in the wood (the median was the shadow). Mask
  against the asphalt of the 1 km photo tile and grow the mask by 2 cells: the half shadow reads as new asphalt.
- The first patch search found 1,178 "patches", nearly all shadow fringes, dark cars beside light ones and road
  edges: keep only dark rectangles with sunlit road all round them (ring test, no light car next to it): 36 left.
- The two halves of a road segmented apart rarely agreed where a stretch is new, and drew a joint along the axis
  almost everywhere: a half next to a new one that is unmeasured or nearly as dark is new too (Survey._halves).
- TriSurface.height(..., "near") needs a zhint for every point: a point without a height of its own goes through
  "high" first (road_wear.top_height), or it fails with IndexError.
- road_wear.outer_edges counts the edge against a pavement as a joint (the pavement is in Sall): kerbed edges never
  reached the drains; they are found on their own (outer_edges(..., Sk=...)).
- Mapillary's map features over the bbox of the AI roads: 89 drains, only about 20 near the map's roads (the bbox
  takes in Italy and the hills): the drains come mostly from the low points of kerbed edges.
- The sidewalks patch moved the pavement tops from roads/surfaces to roads/sidewalks while the road_age patch was
  queued behind it: road_wear would have seen no kerb on the patched zip (crumbled edges along every pavement). A
  step that reads another step's meshes must read them where either order of the finish steps (build or nightly
  patch) leaves them; cancel a queued nightly patch when the zip changes under it (run 39975412003, cancelled).
- Do not point a new material at a game texture the level never used (Italy's t_thin_damaged_edge): game_paths
  does not know where 0.40 keeps it, and a missing texture is a hole in the road. The crumbled edge is drawn here.

## Street photo reference (street_*.py)

- Google Street View terms forbid bulk download and derived data: michi asked twice, it was declined. Use Mapillary,
  Panoramax and KartaView (open licences) plus swisstopo; the step reads extra panoramas only from WORK/sv/pano.
- Mapillary, swisstopo and Hugging Face are blocked from the cloud container: run the network steps in
  street_reference.yml (token from the MAPILLARY_TOKEN secret) and commit only small results. Its devpack job
  commits photos (74 MB): purge them from a branch before it is merged (rebuild the branch without them).
- Pose fits: a fit with a big heading turn and a mediocre building overlap was a false match (a dashcam turned 31 deg).
  Gate on IoU >= 0.45 and >= 0.6 when the heading moved more than 12 deg (street_zone.accept).
- The scene render must open the alleys (street_scene.open_alleys): the 0.5 m DSM closes narrow alleys and
  every photo there failed to fit.
- Hedge votes landed on facades behind the strip when voted at the 3x3 max height: vote just under the cell's own
  top (street_hedges.VOTE_DOWN).
- Facade openings from Grounding DINO: about half the windows missed, eaves bands taken as balconies, a stone arcade
  as a garage. A facade with no detections must never blank a seen wall (facades.Measured.evidence); measured
  facades are off unless MAGLIASO_STREET_FACADES=1 (michi 2026-10-20).
- Roofs: the game's roofs agree with the photos within ~0.5 m (median bias +0.15 m); a one-photo difference is
  noise. Apply only with 2+ photos agreeing (street_collect ROOF_*).
- props_osm: a local helper named like the module-level box() shadowed it and would have crashed the build:
  grep for an existing name before adding a helper.
- Torch with default threads in parallel zone runs oversubscribed the CPU (hours): STREET_THREADS=1 per process.
- pkill with a pattern that is also in your own command line kills your shell (exit 144): kill by PID.
- The photo hedges were applied in understory.main(), which the build never runs: it copies dati/understory.npz
  as it is (prepare_work.py), so nightly #1 had none of them (2026-10-20). Hook new data where the build reads it
  (vegetation.py now applies understory.photo_hedges), and check the build log prints the hook's counts.
- A workflow's commit step pushed nothing: `git pull --rebase` refused because street_collect also rewrote a file
  that was not committed (street_facades.json). Restore the rest (`git checkout -- beamng/dati`) before pulling.
  Tile results stay in the run's artifacts: rerun only the collect with mode=area from_run=<run id>.
- The whole-area run measured 31 roofs off by 0.5-2.9 m, 28 of them too LOW in the game, while the three test zones
  had a +0.15 m bias and nothing to move: a one-sided shift smells of a measurement bias, so they are kept in
  verifica/street/roofs_measured.json and not applied (dati/street_roofs.json empty) until sheets of them are checked.

- Wall tops as a saw (2-3 m teeth, 1-2 m V notches; Magliaso-Pura hairpin at 645,-1005 in michi's video, 2026-10-22):
  walls.wall_geometry looked the photo caps (dati/wall_caps.json, measured every 0.5 m on the outlines of their day)
  up by the exact cm key of each vertex. The outlines are now segmented every 1 m and redrawn, so only one vertex
  in two to six matched, and the top jumped between the cap and the LiDAR crest from one vertex to the next. There
  the survey draws one wall as 2-4 lines 0.2-0.5 m apart and the caps disagree (kerb on the road line, 2.5 m on the
  lines behind, bank 4 m higher): taking the nearest cap only moved the teeth. walls.caps_at takes the highest cap
  within the wall's thickness. Never look up per-vertex data by rounded coordinates when the vertices can change.
  Found by a column check on the released zip (top of each xy column vs its mesh neighbours, ±0.6 m).
- The caps_at fix above did NOT reach the Cantonale: there (24 of 58 points with saw tops in the v3.1 screenshots,
  2026-10-25) the walls are the ROADSIDE walls (rwalls_*, walls.build_roadside from dati/roadside_walls.json), not the
  survey walls. roadside_walls.py smooths a run's height over 8 m but takes its foot station by station (where the DTM
  scan finds the steep rise, 0.25 m steps): the foot jumped 0.3 m every 0.5 m, up to 1.5 m, and the top (foot +
  height) with it. walls.roadside_runs smooths foot and plan line, joins runs < RUN_JOIN apart and drops runs under
  RUN_MIN (the 4-7 m stubs). Before fixing a wall, find WHICH builder made it (shape name: rwalls_ / walls_).
  The survey walls took each top rule per vertex (caps or none, near the road or not, paving or ground under a flush
  top): walls.ring_smooth now smooths the final top along the outline (2 m median + 1 m mean); stubs under CUT_MIN_LEN
  left by the drive-free cut are dropped. Neither builder can run in the cloud (no WORK data): both were checked by
  emulation on the released level (build_roadside with the road mesh as road surface reproduced the released rwalls to
  the mm; ring_smooth applied to the top rings of the released DAEs) and render3d before/after.
- render3d draws grey terrain rising in front of the roadside walls of the Cantonale that the game does not show
  (seen in every view of them, before and after): do not read it as a wall fault.

## Wall textures repeating (wall_textures.py, 2026-12-19)

- michi: "si vedono i pattern subito". The stone texture is one 3 m tile (1.6 m on the road meshes) and the wall uvs
  are fixed in the DAEs/.cdae (U from 0 at every ring, V = world z): a bigger tile needs new uvs, i.e. a build or a
  shape patch + .cdae recompile. Texture-only fix (patchable on a zip): a grey macro detailMap (t_wall_macro_d,
  neutral 128, one repeat per 24 m of wall via detailScale = tile/24, as Italy's asphalt/concrete use theirs at
  0.1) gives every stone a different tone in every repeat, and the base tile's stones were made nearly equal in tone
  (tone came from the tile before: the brown/pale stones were what the eye found again every 3 m). Leaning head joints
  of 0.35 made trapezoid stones that were easier to spot in the repeats: 0.15. Italy's macro detail maps measured on
  the PC: mean 129, std 3-11 (8-bit). The game's detail blend was not checked in game when this was written.

## Buildings closer to the real ones (edifici_veri.py, v3.1)

- The built shapes shift their uvs by whole tiles (bng.write_dae: `T - floor(T.mean)` when the mean is over 2): the
  openings' uvs are not in 0..1, and looking them up in the atlas found no module at all (6,352 of 6,352 triangles).
  Take the fraction, and give the whole-tile shift back when writing new uvs.
- Cameras placed by rule in front of a facade (in front of its middle, 20 m out, eye height) ended inside other houses,
  roofs and walls in half the views. Put the game camera at the photo's own position and heading (the credits of the
  pack): the views compare with the photos (what michi asked) and are on the road.
- The houses a photo shows are often not the site's own: the yellow corner house of Agno (e03) and the red house of Pura
  (e18) were the next block, and the first round toned the wrong houses (the one in the site red instead of white).
  Check each site's photo against its render before and after (look up the blocks near the camera), then fix the spec.
- `bng.LevelFiles` takes a level folder, not a zip: a patch of the released zip unpacks it, runs the step and puts
  back only the files newer than a marker (`zip -@`), which copies the other entries as they are.
- Wall tones are vertex colours = tone / mean(plaster texture), the same as buildings_mesh: light pinks come out
  greyish mauve in the renders; give pinks a little more saturation than the photo's sunlit wall.

## Races (time trials, races.py)

- Mission files go in `gameplay/missions/<level>/timeTrial/<id>/` beside `levels/`, not inside the level folder:
  a zip made from the level folder alone loses them (package.py adds them).
- The game's mission format was guessed at first (no game files in the cloud, beamng.com blocked): copy the keys of
  a vanilla 0.40 mission instead (Italy `timeTrial/002-Asphalt`, loose files in `<install>/gameplay/missions/`).
- Start positions: the game reads the quaternion as the inverse rotation of +Y onto the road, angle = 90 deg minus
  the bearing. v3.0.40 shipped bearing + 90 deg (turning -Y the usual way), checked only against Italy 002-Asphalt,
  whose start faces due east where both readings agree: in the game the car started across the road at Magliaso.
  Check an orientation convention on a vanilla example that faces north or south, not east or west.
- Plain shortest paths over the AI roads cut through village lanes: weight by drivability**4, and follow the
  measured cantonal road by name, including its split pieces `<name>_<n>` / `<name>_g<n>` (traffic thread).
- The cantonal AI road starts with a hook inside the Magliaso junction, and a start position on the start line
  spawns the car on it: trim turn-backs at the route ends and start the car 15 m before the line.

## Night lights

- The street lamps' lights were PointLights of 14 m radius under a head 8.4 m up, one lamp every 30 m: the road was lit
  only in a pool under each lamp (michi, 2026-10-21, "la strada non si vede"). Italy lights its road lamps with a
  SpotLight aimed down (rotationMatrix [1,0,0, 0,0,-1, 0,1,0]; s_lamp_post_street_single_01 1500 lm, range 30,
  inner/outer 100/140; highway 7500 lm from 12 m), brightness = lumen/5000, nightLight "1", isEnabled false.
  Read Italy's values from `content/levels/italy.zip` on the PC before guessing a light's numbers.
- Calibrating lights live in the game without a build: a GE extension in the user folder
  (`lua/ge/extensions/<name>.lua`), michi pastes one console line, it swaps the lights, takes one screenshot per variant
  (`require("screenshot").createScreenshotTracked`) into `screenshots/` and writes a report; read them through the
  approved user folder. In 0.40 `getObjectsByClass("PointLight")` returned nothing and `getField("nightLight")` did not
  match: list lights with `scenetree.findSubClassObjects("LightBase")` as core_environment does (two wasted rounds).
  A file-polling "run any Lua" hook in the game was refused by the permission check: keep the test fixed.
- In a night view from above, the big white cone was the player car's headlights, not a lamp: turn them off first.
- Spot lumen barely changed the picture (3000 vs 6000 alike); range and cone width did.
- fuel_stations.LIGHT (the canopy lights) is defined but never placed: the v3.0.40 zip has no light but the lamps'.

## Traffic and AI

- Splitter islands stood in the AI lanes (v3.1 visual check, spot 1102: a car set mid lane at the Magliaso
  roundabout exit stood on the island, where the traffic crashed): swissTLM3D draws most roundabout arms and many
  roads with a refuge as ONE line down the middle of the island, the AI road follows it and its two lanes (a quarter
  of the width either side) run along the kerbs or over the island. 85 lane lines crossed 45 of the 124 islands.
  islands.island_lanes (in the islands finish step, which knows the raised islands) splits such a road there into
  two one-way roads, one each side in the middle of the free carriageway, or moves it to the side with room.
  Measured on the released v3.1: 51 lane lines on 23 islands left (mostly the Agno junctions), network pieces and
  dead ends unchanged (34 / 647). Three things it took:
  - _ease must never move a road's end node (np.interp with the end both pinned at 0 and in the measured keys
    took the measured value): the first try cut 19 pieces off the network (pieces 34 -> 53, dead ends +76).
    Check ai_roads.graph_report before/after any change to AI road geometry.
  - two roads meeting end to end in the middle of a long median each converged on their common node: the lanes
    crossed the island in an X. Such ends (exactly two two-way roads, both with an island near) stay open and the
    pieces are joined at the midpoint of their ends.
  - races.route_line chains a named road by "<name>(_g?<n>)*": the pieces past an island are "<name>_i<n>"
    (the way on), "<name>_j<n>" (the other direction, not chained) and "<name>_i<n>_0" (after it); the regex
    now takes _i too. A new piece naming must be checked against every reader of the AI road names.

- AI network as map.lua builds it (thread "Sistemare a fondo il traffico AI", 2026-12-17/18, finish step ai_graph):
  the cause of "cars into alleys" and "against the arrows at the islands" was map.lua itself. With autoJunction on
  (the default; v3.2 never set it) mergeOverlappingNodes joins ANY two nodes of different roads closer in plan than
  the larger half width, with no height test, then T/X junction passes snap more: the island twins (_i/_j) were
  fused again, rings cut across, the alley tlm_1052 (1.8 m under the Cantonale above Magliaso, where the v3.2 AI car
  rolled over) joined to it, overpasses joined (dz up to 2.5 m). Found by running the game's own map.lua offline:
  navsim harness in /mnt/project-files/traffico_ai/navsim (game code, never into the repo). Measured on v3.2: 136
  phantom and 136 missing junctions; after ai_graph 16/26, all benign (junctions 2-4 m apart that map.lua's later
  passes still join: end nodes merge within the node radius even with autoJunction false, and optimizeNodes clears
  noMerge on the edges it simplifies).
  - map.lua's first pass joins end nodes at one point only when their widths differ by < 0.1 m; otherwise
    optimizeNodes removes the through road's node first and the side road hangs (first prototype: new dead ends).
    ai_graph gives all ends at a junction one width.
  - Two roads along the same two nodes are ONE link in map.lua: island_lanes made 6 pairs of opposite one-way twins
    on one line (short islands, eased offsets pinned at both ends) and one direction was lost: Agno's centre (7 km)
    could be entered but not left. Check the DIRECTED strongly connected pieces of the traffic, not only pieces.
  - island_lanes also paired the open joints of two neighbouring islands i to i (Magliaso roundabout entry, 752,-1100:
    a point where one-way roads only leave, another where they only arrive); one TLM one-way stub was drawn backwards
    (tlm_277, Agno). ai_graph.one_way_joints repairs both and reports one_way_only_points_left.
  - The first unkink dropped every node turning > 110 degrees and straightened a 35 m switchback (review subagent):
    drop only spikes and zigzags that move the line little. After snapping a ring, the arms' nodes inside it made
    spikes into the middle and dead ends in map.lua: they go (RING_ARM).
  - Gating (gatedRoad = map.lua type private) narrow / steep / stub roads cut pieces off, also directed ones (a stub
    was Agno's only way in): reconnect works on the directed graph. Narrow must be read on the interior nodes of the
    original road (_family), the junction ends were widened. The gating is recomputed from scratch (only
    drivability BANNED roads stay gated) so the step is idempotent.
  - The harness's edgeCompare patch: the unpatched game errors in linkMap (nil lanes) on the ORIGINAL v3.2 roads in
    3-4 places (review); on ai_graph's output the case never occurs. Unverified engine defaults the harness assumes:
    DecalRoad useSubdivisions false and startTangent/endTangent false (control points, not edges).
  - Not known from the cloud (no traffic.lua): whether the traffic's random routes and spawns avoid private roads.
    The in-game test must look at it.
- In-game test of the v3.2 nightly ai_graph (2026-12-18, 0.41, 12 cars, 4 spots x 4 min,
  beamng/verifica/traffico_ai/test_gioco/report.md): traffic still stalls after 90-150 s at the Magliaso roundabout,
  the Cantonale and the switchbacks, now because of CRASHES (wrecks left on the carriageway), not queues behind the
  player. Found:
  - the AI graph nodes tlm_2382, tlm_391, tlm_392 lie ~6 m under the bridge deck north of the roundabout (~790,-1090;
    nodes z 293.6-294.7, cars at 300): cars circle there, reverse and pile up (12 car-car crashes). Compare car z with
    the link z (dz.py) after any change to AI node heights on bridges.
  - a traffic car drove 25 s along the private alley tlm_1052x from (684,-1021): private does not stop a car that is
    snapped onto the alley where it runs 3-4 m beside the Cantonale (680-686, -1037..-1010).
  - switchbacks strada_cantonale_11..136: cars hit the guardrails (italy_guardrails_basic within 1.5-3 m of the crash).
  - Agno tlm_15762-15763 (2290.5,632.6): 7 crashes of 5 cars on the centreline, no forest/items object within 6 m
    (probably a building or wall mesh across the road).
  Test harness pitfalls (0.41): an extension name with "_" is read as a folder path (traffico_test ->
  traffico/test.lua, "extension unavailable"): name it without underscores. map.getMap().nodes keeps each link on
  ONE of its two nodes only: look up nodes[a].links[b] or nodes[b].links[a], or one-way/drivability checks and
  link enumeration silently miss half the links. findClosestRoad near a roundabout returns the exit leg for cars on
  the ring, so "wrong way" flags there need the trace checked. Cars are not repaired between spots: reset them, or
  wrecks from one spot spoil the next one nearby.
- Why the AI nodes lay 6 m under the bridge north of the Magliaso roundabout (fix of 2026-12-18): map.lua builds the
  graph from the DecalRoad's EDGES (getMiddleEdgePosition, RDP-simplified) whenever useSubdivisions is on, and the
  engine default is ON (our JSON never set it); those edges are projected onto the TERRAIN, so on every bridge and
  viaduct the AI path ran on the ground under it (game node z = .ter height to the cm; 102 traffic roads have nodes
  more than 1 m over the terrain). ai_graph now writes useSubdivisions false: map.lua takes the control points and
  their widths, which is also what the navsim harness had assumed all along. Check a navgraph assumption against
  a node height read in the game before trusting the offline simulator on it.
  The fix alone did NOT work (in-game test 2, 2026-12-18 nightly 13:08Z, beamng/verifica/traffico_ai/test_gioco_v2):
  with useSubdivisions false the zip has the bridge nodes at z 300.5, yet in the game tlm_39/tlm_238 nodes and the
  navgraph are again at 293.6-296.6, because the engine drops a DecalRoad's CONTROL POINTS onto the terrain too unless
  the road has overObjects true. Setting overObjects at runtime (setField+postApply) changes nothing; overObjects true
  in the level file keeps the nodes at 300.6 and the navgraph follows (tested with a mods/unpacked override of 4
  roads). ai_graph.over_objects now writes "overObjects": true on every road with a node more than 1 m over the
  terrain (highest of the 4 vertices round it; 61 roads), and only there: a road under a bridge must not climb onto
  the deck. Not yet read back in the game. Always read the
  node z in the game (getNodePosition or map.getMap().nodes) after a change to AI road heights, not just the JSON.
  Test 2 also found: cars stall in a queue behind one wreck in the switchbacks (crash at 8-10 m/s against
  guardrail/oak at -174,-124 and -206,-223, 5 intact cars stuck behind) and in Agno behind car 35061 at
  (2382.6,663.1), 6 intact cars queued on tlm_601..2311; the car placed at the alley/Cantonale fork (682,-1018)
  hits something at (682.6,-1013.4) at 2 m/s in both tests.
  Test 3 (nightly 13:46Z, overObjects true on the 61 roads with a node >1 m over the terrain, test_gioco_v3):
  bridge nodes read 300.5-300.6 in the game, roads passing under tlm_133 (tlm_410, tlm_2713) and the alley stay on
  the terrain, no link with car-graph dz >2 m; at the bridge no more crashes/circling. Still stalling: cars hit the
  street lamps italy_light_single at (459.1,-963.7) and (287.2,-892.3) beside the Cantonale (6 hits over tests 2-3,
  7.6-11.5 m/s), the alley/Cantonale fork (683,-1013) in all three tests, and queues on the roundabout's south side.
- ai_graph.lane_clear (2026-12-18) moves or narrows a traffic road's line where something with collision stands in
  a lane (the Agno porch at 1.75 m, the Pura lamp), from the level's own shapes, game models and forest items, and
  gates the road (reconnect weighs it BLOCKED_COST) where there is no room. Failed tries on the way:
  - measuring the distance to segments but moving one node at a time never converged (moves added up): push a
    segment's interior nodes together, and turn an end segment about its end node;
  - narrow two-way roads with autoLanes off were taken as one lane: only one-way one-lane roads are;
  - the road surfaces (road_m3, sidewalks, markings) counted as obstacles: the AI line runs under the crown and the
    crests, so the Cantonale was "blocked" by its own asphalt (OB_SKIP);
  - CAR_GAP 0.15 / NARROW_TWO 2.2 blocked 504 roads; 0.05 / 2.0: 442;
  - accumulated moves took a 3-node road's middle node 13 m off: the cumulative move from the original line is
    capped (SHIFT_MAX 2.5), and a move that folds the line (> KINK_NEW 40 degrees, 15 more than before) blocks
    the road instead (moves beside an end made 60-80 degree kinks on 15 traffic roads);
  - a second run of the step changed 2 to 467 roads in turn, from five separate causes: ring_snap and lane_clear
    pulled a roundabout node back and forth (ring roads are skipped); a blocked road went back to the line of the
    current pass, not of the first; obstacle points were read only within 7 m of the CURRENT lines (now 11.5 m);
    the search is sensitive to the 5th decimal (input rounded to the 4 written decimals first, push targets half
    the test's tolerance so the rounded line still passes); and gatedRoad's key order. Compare the written files
    byte for byte (cmp), not road counts. Result on the v3.2 nightly: traffic 155.3 km (was 170.7), one strongly
    connected piece, 47 blocked roads reopened for connectivity (listed in the report), 34 s.
  - The Cantonale above Magliaso (strada_cantonale_i3_0, 26.7,-678.3): the AI line runs 2-3 m off the carriageway
    with a wall across it. KEEP roads are never gated: reported (blocked_kept_roads), not fixed.
- Hairpins strada_cantonale_1 (crashes into the guard rails in the 2026-12-18 test): the AI line is centred on the
  asphalt within 0.5 m and the rails stand 0.3-0.5 m beyond the AI road's edge: geometry is not the cause; look at
  speed and car dynamics in the next test.
- Started a full build on GitHub Actions for one thread while the other v3.0.40 threads were still working;
  michi stopped it. In a combined round, build only once, when every thread is ready (traffic_build.yml is manual).
- Merging the whole scalini branch into the traffic branch pulled 490 fix_review dumps (~850k lines). Base a
  thread branch on the integration branch and bring over only your own files.
- The cloud container cannot reach data.geo.admin.ch and the other data hosts: run analyses that need the
  downloads on GitHub Actions (traffic_probe.yml), not locally.
- BeamNG 0.40 vehicle/ai.lua ignores the "yield" signal action (only stop/briefStop/alert are handled). At a
  junction without a signal the AI yields when it turns or when its road has a lower drivability than another
  road there, so give way is a short lower-drivability piece (markings_rules.give_way_drivability).
- DecalRoad `speedLimit` is in m/s; without it the AI guesses the speed from the width (too fast on narrow
  roads). signals.json `sequences` is an object `{}` as in Italy, not a list.
- With autoLanes the game gives a road one lane until 5.4 m wide, so two-way cars meet in the middle: set
  autoLanes false and one lane each way from 4.5 m (ai_roads.lanes).
- info.json country: the game only knows usa/germany/italy/france/japan; anything else weighs no country.
- Welding road ends by snapping to the nearest node made V-shaped zigzags: snap an end only onto the other
  road's end, otherwise insert a node on it (ai_roads.weld, NODE_SNAP 0.5 m).
- Village speed zone from building counts: 60 buildings within 100 m left Magliaso's roundabouts at 80 km/h;
  25 within 150 m matches the signs.
- Roundabout give-way points found on the OSM ways landed on the ring: move them onto the entry road's
  incoming lane (snap_ring_signals), or the game binds them to the ring.
- A workflow edited by a script got a mis-indented step and failed at once on GitHub (no jobs): check every
  edited workflow with `python3 -c "import yaml; yaml.safe_load(open(f))"` before pushing.

## Sounds

- Event names copied from an old forum list (BeamNG 0.2x: `Church_Bells_01`, `Jungle Rock>River Large 01`, Italy
  `Water QP04`...) do not exist in 0.40, and a whole feature (bells on the hour, birds/crickets by time of day with a
  mod Lua) was built on them and thrown away. Check the event list of the installed game (`dati/ambient_events.json`)
  before designing around a sound. 0.40 ambient events: `Ambient>Water>River/Waves/Waterfall`, `Roomtones>*`, `Wind>*`.
- Never rerun `ambient_sounds.py --scan` on 0.40: it finds no paths in the trie bank and would overwrite the
  hand-written `ambient_events.json` with an empty list.
- An FMOD event fixes its own range and looping (`isLooping`, `maxDistance` of the SFXEmitter do nothing with `track`);
  a 2D event (or a roomtone that may be one) placed as an emitter is heard everywhere at full volume. Turn such a
  sound on only after listening in the game (the "use" entry of `ambient_events.json`).
- The cloud container cannot reach documentation.beamng.com or the game files (proxy 403): get facts about the game
  from the PC (the integrator's RC session), not from guesses.

## Landmarks (churches, bell towers, cable car)

- The cloud container cannot reach swisstopo, Commons or Mapillary, and Actions artifacts and logs are blocked by
  the proxy: `.github/workflows/landmarks.yml` (bump its `# stamp:` line to rerun) commits a small dev pack to
  `beamng/verifica/monumenti/pack` and `landmarks_preview.py` renders before/after from it in about 4 min a site.
- Actions caches are per branch: the first run of a new branch downloads everything again (about 13 min).
- Contact sheets made of CC BY-SA photos must not go into git (they are derivatives, the repo is CC BY-NC):
  they are in .gitignore, only `sheets/credits.json` is kept.
- The survey often keeps a church's roof as a separate object without walls: query buildings by their boxes,
  and take the roofs over a footprint from those objects (`landmarks.roofs_of`), or towers come out roofless.
- Round towers are many narrow facets (none wide enough for a module): use `landmarks.round_faces`. A tower with a
  lantern on top: take the eaves of its widest faces, not the median of all.
- A facade polygon can be split by a slot of a few cm (a downpipe in the survey): close it before `fits`, or one
  side of a tower got no bell chamber.
- A sacred block of the survey can hold a whole village core (Bedigliora) and the register gives it to a house:
  `landmarks.split_tower` draws its tower anyway.
- Heights stored as uint16 cm wrap after 655 m: the cable car climbs 900 m (decimetres there, `dtm_unit`).
- `bng.write_dae` subtracts the origin itself; do not subtract it again in the geometry.
- `landmarks_preview.py --before` must also switch off `landmarks.USES`, or the "before" shows the new details.
- Force-pushing this branch or merging another thread's branch into it was blocked: hand the branch over and let
  the integrator merge it.

## Working with cat (the owner)

- Show the 3D renders and wait for cat's OK before running the GitHub Actions rebuild workflow. No PRs
  or merges without asking.
- Keep the README "Known limitations" up to date when one gets fixed.
- Reply in Italian, times in CEST, few subagents.
- v3.0.40 and later rounds: one thread integrates and builds; only it opens the release PR. Two other threads opened
  PRs (#80, #81) from branches that carried the whole integration branch to main and they had to be closed.
- Untested builds for michi go to the GitHub pre-release "nightly" (`nightly_build.yml`, started by changing
  `beamng/nightly/stamp.txt`), never the latest release; michi tests them on the main PC.
- Document every error and failed attempt in this file, under its topic (michi, 2026-10-20: "sempre").

## More detail, summer meadows (thread "Aumentare molto il dettaglio del Malcantone", 2026-12-12)

- An RC session rewrote BeamNG's settings\settings.json from PowerShell with a UTF-8 BOM: the game could not read it,
  took it for a game update, moved the user folder's lua\ge\extensions\mngestate.lua into a
  `<date>__update_to_v0.40.6.0` backup folder, cleared temp\levels\magliaso_pura (9 min reconversion at the next load)
  and left the mods off. Never write the game's json with Set-Content / ConvertTo-Json -Encoding utf8: use
  [IO.File]::WriteAllText(path, text, (New-Object Text.UTF8Encoding $false)), or change settings from GE Lua
  (settings.setValue).
- After stop_remote_control the folder tools (device_stage_files, device_bash...) were again missing from the thread's
  tools although get_device_info still listed the connected folders (same as 2026-10-21): copy the results you need
  (screenshots) while the route is open, or have the RC session pack them for michi.
- Live tests of GroundCover and sky need no build: Sim.deserializeObjectsFromText("[<json>]", true, true) creates the
  objects from items.level.json-style JSON (with __parent), loadJsonMaterialsFile() loads new materials, obj:serialize
  keeps the old ones to put back (beamng/verifica/dettaglio/mngestate.lua). ECA's tall "seeded grass" and spring flower
  atlases live in /assets/materials/foliage (global), so the level can use them with its own material definitions.
- Beamtal (SkyFall, 218 km2) as a performance reference: terrain 16384 @0.9 m driven on directly (roads = DecalRoads),
  buildings with 3 LODs + a separate simple collision mesh, 4k TSStatic mostly without collision, 337k Forest items,
  GroundCover radius 34-58 m with an in-game draw-distance setting, terrain textures base 4096 / detail 240 m / height
  blending. Ours (v3.1.2): base 1024, detail 160 m, no height blending, one LOD, collision = visible mesh.

- v3.2 finish steps season / road_wear (blotches, repairs) / lod, tried on a cp -al copy of the v3.1.2 nightly
  (2026-12-12): road_wear reran in 4.5 min, lod in 4 min (PATCH_WORKERS=3). groundcover.grass_step drops EVERY
  GroundCover of the vegetation group, the undergrowth and wood grass too: never patch a built level with it; the
  season step replaces only the meadow covers by name (groundcover.MEADOW_COVER_NAMES).
- lod.py first skipped every far level: `s.count('"<base>_a')` was meant to count the LOD nodes, but the name is also
  the instance_geometry's and the geometry's name (3-4 hits for one level). Count `<node id="<base>_a`.
- Keeping the mesh's border corners in vertex clustering kept most of a road tile: every outer edge of a carriageway is
  a border (52k of 77k triangles left). Keep only the corners on the 128 m tile lines (where the next tile joins). The
  skin's collision mesh keeps its borders (its outline on the terrain, the fringe pieces) and the triangles near paved
  ground: only -19 % collision triangles (25.9 -> 21.0 M). Clustered road far levels take the HIGHEST z of a cluster
  (a mean can sink under the terrain carved 10 cm under the road). Merged tiles with detail size 2 written by the late
  finishing steps are mostly single small objects, culled early anyway (size in px compares to their own radius).

- In-game test of the patched v3.1.2 nightly (road_wear + season + lod, 2026-12-12, the main PC, D3D12): skin
  Collision Mesh works (10 raycasts on the Colmesh within 1 cm, terrain 0.06-0.77 m under), static collision 55.8 -> 49.8 M
  triangles, physics load 76 -> 43 s, FPS +9-12 over the live summer test at the same 6 spots; cold-cache load 581 s
  (objects 504 s) vs 488 s of the summer test. After a cleared cache 1.5 min after the load is not enough for the
  textures (first pass 6 fps, NO TEXTURE): run the camera tour twice and keep the second. ai.setMode('span') from the
  Magliaso spawn (747,-1094) turns into the alley at (684,-1021) and rolls over. t_island_bollard_b.color.png (16x448) is
  refused by the game (not a power of 2). The minimap was empty during the test (cause not looked at). The game moved
  itself to DISPLAY5 at 60 Hz with the main monitor off: restore settings.json after such a test. The test thread's
  folder tools were gone again after stop_remote_control: the screenshots stayed on the PC.

- Grass at the road edge (michi 2026-12-12, "non mi piacciono le texture dell'erba vicino alla strada"): the verge layers
  (GrassVerge/GardenGrassVerge, no GroundCover since v2.4) showed the bare terrain texture t_grass_01 at 4 m and full
  contrast, big painted strokes. Tested live (mngerba.lua, TerrainMaterial.findOrCreate + setField, then
  tb:updateMaterial(i, tb:getMaterialName(i)) refreshes the terrain at once): a finer, calmer detail (season.CALM_GRASS)
  looked better at the same FPS. A GroundCover on the verge layers put tufts 0.5-1 m into the lane: the verge vertices
  run under the road. Finish step verge_grass moves only verge vertices whose four squares are clear of every paved top
  face (+0.4 m) to the twins GrassEdge/GardenGrassEdge with short grass. Its first run rasterised with
  optimize_level.parse and never ended (40 min): parse takes the parts of EVERY geometry of a DAE with the vertices of
  the first, and after lod the road shapes have far levels, so it made triangles of hundreds of metres. Read one
  geometry with lod.parse_geom(s, "g") in anything that runs after the lod step.
- In-game test of verge_grass (2026-12-12/13, the main PC): the RC session first started an OLD BeamNG 0.37.6 in
  D:\steamm (michi never installed it knowingly): it showed NO TEXTURE everywhere, crashed on the level and rewrote
  settings.json (restored from the backup). The right game is G:\SteamLibrary\steamapps\common\BeamNG.drive\Bin64\
  BeamNG.drive.x64.exe (0.40.6): check the version in the window title / log before any test. A "zz_" override zip in
  mods does NOT win over another zip of the same level: extract it to mods\unpacked (then point its db.json entry back
  at the zip when removing the folder). Hide the game UI (ui_visibility.set(false)) before screenshots.
  Result: no tufts on asphalt, short grass only 3-5 m from the edge (sparse), the 2-3 m next to it stays texture;
  -1 to -5 fps at Magliaso / Tresa / upper meadow vs B.
- In-game test of verge_grass v2 (edge tufts as forest items, 2026-12-13, the main PC, 0.40.6): an unattended run
  works with `Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext <ext>` (ext in the user
  folder's lua\ge\extensions, start the tour from onWorldReadyState(2) + 25 s; beamng/verifica/dettaglio/verge2/mngverge2.lua).
  The game runs several processes named BeamNG.drive.x64 (CEF): a RAM sampler that takes the first one reads ~90 MB;
  take the one with the largest working set. Results: 1.36 M tufts, cold load 593 s (= nightly), FPS within +-2 of D,
  process private memory peak 28.9 GB on a 31 GB PC (watch it), VRAM 7.8 GB; tufts reach the asphalt (half within 0.5 m),
  none on the carriageway or floating, but the pale gravel terrain strip still shows under them.
- In-game test of verge_grass v3 (2026-12-13, beamng/verifica/dettaglio/verge3): gravel strip gone, 1.91 M edge items, cold load
  596 s, private bytes unchanged (28.8 GB peak) but working set +1.5-3 GB in game, FPS -1..-4. The first spot of the second
  round was measured during a stall (3.7 fps) with the meadow GroundCover not yet drawn: with a cold cache, wait longer
  before the second round (or measure the first spot again at the end) and check every photo for a missing GroundCover.
  The edge band (scattered tufts over painted ground) still reads sparser/lower than the dense meadow GroundCover behind it.

- Nightly with verge_grass v3 on michi's PC (2026-12-13): roads all orange "NO MATERIAL" and no edge tufts ("ForestItemData
  named 'edge_lawn_a' was not found", log cut at 15000 lines). Cause: the released v3.1.1 (mods/repo/magliaso_pura_v311.zip,
  re-enabled after the tests) and the nightly zip were BOTH active: the old zip's files covered the new ones. Telling michi
  "put it in mods in place of v311" was wrong, v311 lives in mods/repo: say "disable v311 in the Mod Manager" and check
  mods/db.json for two active magliaso zips first when a screenshot shows missing materials.
- Same test: a 5 m band of bare lawn along a pavement was the survey's GardenGrass, which had only a 10-22 cm lawn in
  grass_close (no tall grass, flowers or long grass): summer gardens now take the meadow's covers. Road textures
  flickered up close: road_wear's v3.2 blotch layer (3 mm) lay 1 mm under the age layers (4 mm) and the repairs (5 mm)
  1 mm over them over the whole width: wide overlay layers now 2 mm apart, all under the paint (20 mm).
- optimize_level.parse read the vertices of the first geometry but the triangles of all of them: road_wear rerun on a
  level after lod took 20 min (1204 s for the edges alone, "11,445 km of edges") instead of 4.5 min. Fixed by the
  buildings thread (iw0ihf 3a079f9, first geometry only). verge_grass is not idempotent: a second run on its own output
  finds more meadow corners (its paved_to_verge vertices) and lays 2.89 M tufts instead of 1.91 M.

## Hard edges between wood and meadow (thread "Sfumare i bordi netti tra bosco e prato", 2026-12-19)

- michi's v3.3 screenshot (free camera over a road in the wood): a sharp, smooth-curved line between the brown leaf
  litter and the green meadow. It is the terrain layer map: one material per vertex (1.5 m) and the game blends two
  neighbours over one square only, so every forest/meadow outline of the land cover is a 1.5 m switch (terrain.WARP only
  makes the line wavy; outside the survey the WorldCover classes even leave straight rectangular blocks).
- Finish step edge_blend (after verge_grass, 41 s, 2 GB, .ter only): in a band of BAND_M 7 m (+-45 %) on both sides the
  share of forest floor goes 0 -> 1 and a noise decides per vertex. First try (5 m, clumped noise FINE_M 1.6 / weight
  0.55) only moved the line into a ragged but still hard edge in the top-view previews: the dither must be mostly
  per-vertex (FINE_M 0.9, FINE_W 0.8) for the game's one-square blend to mix the two materials. Meadow -> forest takes the
  light twin (edge of the wood), or the verge twin near verges, paved ground, Bank/rock and slopes over 35 deg (where the
  skin is): forest_mosaic's rule "no forest layer under the skin or within 2 squares" holds. It does NOT read the skin
  meshes: v3.3 ships .cdae, which skin_cells cannot parse. Not idempotent: it writes art/terrains/edge_blend.txt
  (json inside, not .json so the game never reads it) and does nothing on a level that has it.
- michi found 7 m too wide and asked for a change over about 5 m: BAND_M 3 m each side (+-25 %, the smoothstep's visible
  part is ~5 m), FINE_M 0.6, FINE_W 0.9: 506k vertices instead of 1.17 M.
- The strip behind the guard rails (michi 2026-12-19, Cantonale above Magliaso, ~640,-990: "macchie di fogliame e ghiaia
  con bordi netti") is ForestFloorVerge (orange t_forest_ground), Bank and Rock (t_dirt_rocky, reads as gravel) in 1.5 m
  blocks, plus GrassVerge. All are layers without GroundCover, so edge_blend.verge_dither swaps them freely within
  STRIP_M 6 m of Asphalt/Concrete: each takes the layer of a bare vertex up to JITTER_M 2.5 m away (264k vertices).
  The terrain Asphalt layer just past the road mesh (the grey shoulder in front of the rails) is left as it is: the
  cloud cannot read the .cdae road meshes to tell it from a terrain-only lane.
- Preview without the game: the layers in flat colours, upsampled bilinearly (that is how the game blends neighbours),
  top view; render3d colours the terrain by the NEAREST vertex and cannot read the .cdae shapes of a released zip.

## Wall-foot teeth and pale rock on the banks (thread "Correggere muri a secco e roccia delle scarpate", 2026-12-13)

- The green/grey saw at the foot of the dry stone walls on the meadows (michi, nightly v3.1.2) is the terrain grid, not
  the wall mesh: squares of 1.5 m with corners on both sides of a wall rise from the foot to the ground behind within
  one square (walls.carve_terrain), and along a wall diagonal to the grid the part in front of the face is a row of
  pyramids. Measured on the nightly: 22 % of the exposed wall-foot samples had terrain > 0.5 m over the foot 0.05-0.4 m
  in front. Finish step wall_teeth (after wall_gaps) lowers the vertices behind the face until the terrain in front
  stays at the foot (+8 cm), on the game's split of each square (rivers.terrain_at: even squares 00-11, odd 10-01).
- First keep-out (no vertex of a square touched by any road/building face) blocked 75 % of the fixes: walls hold up
  yards and roads, and roads/surfaces also has the vertical mp_road_wall faces. Now a square only limits the drop to
  the lowest point of the meshes in it, and not at all when their up faces cover it whole. The first version of that
  kept per-shape np.unique lists and folded them every 200 shapes: 25 min and still going (sorting the whole set again
  and again); dense n*n arrays (min z float32, coverage bits uint64 with bitwise_or.at) take 3 min. Collecting every
  sample first was OOM-killed at 15 GB. Not idempotent: on its own output it would lower 138k vertices more (the
  ones held by meshes, and faces that count as exposed once the ground behind them is lower): run it once on a zip.
- The pale rock patches on wooded banks (same screenshots): the rock's vertex colours were ~0.65 against ~0.40 of the
  earth round it (ROCK_TONE x OLD_ROCK_TEX_MEAN / ROCK_TEX_MEAN, textures of the same mean): 1.6 times brighter. Finish
  step skin_rock (after skin_blend; on a nightly after lod) takes the colour of the bank earth within 8 m (not the
  fringe: its colours are lighter and pulled the reference to 0.54), and pushes rock points OUT (never in: the terrain
  is only a few cm under the skin) by a ridged noise, away from the rock border, the fringe and the roads. Not
  idempotent (the push adds up): run it once on a zip. steep_skin.read_skin_dae fails on a level after lod (the
  Colmesh geometry has no colour array): read the geometries by id.
- render3d views of a whole cliff (skin_1024_5632, the lake shore) said nothing about the patches: pick small rock
  patches in wooded tiles (dark bank colour) and put the camera 25-30 m out along their mean normal.

## Wall textures from the photos (thread "Rifare la texture dei muri dalle foto", 2026-12-17)

- The "white" walls in the game (michi: Magliasina entrance, all walls) are Italy's medieval_stone_wall, a baked prop
  texture of pale limestone, on mp_wall_stone (survey AND roadside walls: 1.94 M of 1.94 M wall side triangles are
  stone, concrete only 4,200) and mp_road_wall; the caps and concrete walls took Italy's light t_concrete_damaged.
  render3d's stand-in for the Italy texture (render3d_textures.stone_wall) is darker than the game draws it: a cloud
  "before" render does not show the white look, the v3.1.1 in-game screenshots do (v311-driver-hairpin-step-fixed).
- The Mapillary dashcam photos (foto_strada.zip on the draft release foto-strada) have a strong blue cast from the
  windscreen: read the wall colours from the panoramas / phone photos (dati/wall_materials.json: stone median
  0.61/0.58/0.53), not from the dashcam frames.
- wall_textures.py (finish step wall_textures, after wall_teeth): coursed grey gneiss at the meshes' own uv tiles
  (3 m walls, 1.6 m road faces), grey cap, mid-grey board-formed concrete. First draft: joints far too wide (the half
  joint was computed as a fraction x 2 of the block and the course wave was 2.5 cm): read the texture at 1:1 before
  rendering. With stones at 0.5 sRGB the render read darker than the photos: STONE_GAIN 1.14 (mean 126 sRGB).
  Only textures and materials change: the step is idempotent and patches any built zip (A or B, .dae or .cdae).
- In-game test on variant B (2026-12-17, 0.41.0, kit beamng/verifica/muri/test_gioco): an overlay of the PNGs + the two
  materials.json in mods/unpacked wins over opt_B's files, no errors, load 111 -> 112 s. Seen in game: joints near black
  and too marked (looks drawn), the grey a little blue, light blocks repeating on long walls. The render pose
  magliaso_ponte (798.7,-1106.6) puts the game camera inside a bush: render3d draws no shrubs there.
- PowerShell `Start-Process gh -ArgumentList @(..., 'Accept: application/vnd.github.raw', ...)` splits the header at the
  space ("accepts 1 arg(s), received 2") and writes empty files: pass the header quoted from bash, or call gh directly.

## Website (web/, wintrymichi.ch)

- wintrymichi.ch is NOT on GitHub Pages: its DNS is at orcwebhosting.ch (cPanel, LiteSpeed, also the mail for
  info@wintrymichi.ch) and v3.0 had been uploaded there by hand (Last-Modified 2026-10-17). pages.yml failed for two
  months on a Pages setup that could never serve the domain, and notes said "only michi can set the Pages source".
  Found 2026-12-11 by reading the live site's response headers and the NS records (DoH from the browser; the container
  cannot resolve the domain). pages.yml now uploads web/ over FTPS with FTP_* secrets (or one FTP_LOGIN secret of KEY=value lines, as michi set it); the site folder on the FTP is wintrymichi.ch. The first upload failed: "certificate common name doesn't match requested host name" (the shared host's FTP certificate is for the server's name); the workflow now reads the CN from the verified certificate and connects to that name. Moving the DNS to GitHub would
  also move the mail: do not.
- Files keep their names between versions, so browsers and the host's LiteSpeed cache can keep serving the old ones: michi saw the old map.svg after the v3.1.1 upload (2026-12-11). index.html now asks for map.svg, style.css and consent.js with ?v=<version>; bump it with every release. Bump it also when one of those files changes between releases (style.css?v=3.1.1-2 for the trailer).
- The site's trailer (#showcase) is streamed from raw.githubusercontent.com (trailer/Malcantone_trailer.mp4, remuxed with
  -movflags +faststart so it starts before the whole file is down). raw serves it as application/octet-stream with
  nosniff and Range (206): fine for <video> in Chrome and Firefox; Playwright's Chromium has no H.264, so playback
  itself could not be tested in the cloud, only that nothing is requested before play. jsDelivr's GitHub CDN would
  serve video/mp4 but refuses files over 20 MB (and is blocked here).
- pages.yml copies only the files it names into the site: a new page or asset (privacy.html, consent.js, ads.txt, fonts/)
  missing from that cp line is a 404 on the live site. Check the cp line whenever a file is added to web/.
- The cloud container cannot reach img.youtube.com, www.googletagmanager.com or pagead2.googlesyndication.com (proxy 403):
  the showcase uses a plain link instead of the video's thumbnail, and the consent banner was tested only by checking
  that no Google request is made before consent and that both scripts are requested after "Accept all".
- The hand-made banner (Accept all / Statistics only / Reject all) was replaced the same day: in the EEA, UK and CH
  Google serves ads (even limited, non-personalised ones without cookies) only with a Google-certified IAB TCF CMP, so
  visitors who refused, or used a home-made banner, got no ads at all. Now Google's own banner (AdSense Privacy &
  messaging, GDPR message created by michi) asks; the head loads gtag.js and AdSense for everyone with consent mode
  denied by default in those regions. Deploy such a change only after the GDPR message is PUBLISHED in AdSense, or
  the site has no banner in the meantime.
- Google's banner never showed in the day it was live: Privacy & messaging messages are served only to sites AdSense
  has approved ("Ready"), and wintrymichi.ch was still in review (fundingchoices loaded, no message). On 2026-12-12
  michi asked to switch the ads off: AdSense script, meta tag and ads.txt removed, the own banner is back for
  Analytics alone (Accept / Reject, gtag.js only after Accept). pages.yml never deletes files on the server, so it
  removes ads.txt with an explicit `rm -f`; delete any other file dropped from web/ the same way.
  Twenty minutes later michi asked to put AdSense back ("rimetti adsense"): the ads-off merge was reverted, so the
  site is again on Google's CMP (no banner at all until AdSense approves the site). Ask before removing a paid/ads
  feature whether it is for good.
- Claude in Chrome does not see michi's own tabs (only its own tab group): open the AdSense page in a new tab, it uses
  his signed-in session. On 2026-12-11 the AdSense account (pub-6167680812534151) was deactivated for inactivity;
  michi reactivated it himself.

## main is the Malcantone only (2026-11-07)

- PR #113 (switzerland-builder, which carries the whole `ticino` branch) was merged into main by mistake: 324 files,
  the Ticino and builder code, and it DELETED every Malcantone workflow of main (nightly_build, v3_build_test,
  release_*, pages...) and replaced the README. michi: "lasciare il malcantone nel main". Undone by a revert of the
  merge (`git revert -m 1 2f8b257`, PR from claude/project-thread-nc6c38), no force-push: main's tree is again the one
  of 33dc6d2 (v3.1.1). The Ticino work stays on `ticino` and `switzerland-builder` (untouched by the revert).
- Ticino and builder PRs go against `ticino` / `switzerland-builder`, never main: check a PR's base before merging.
- Git now counts those commits as merged into main. If they ever must go into main for real, revert the REVERT commit
  first; a plain merge of switzerland-builder would bring in only its newer commits.

## More building detail (thread "Edifici più dettagliati", 2026-12-13)

- The black "footbridge" between two houses at Pura (Malcantòn shop, michi's v3.1.2 nightly screenshot) was the sign band
  of shopfronts.big_store: one box from u0 to u1 of a 53 m facade line whose faces were gathered from walls staggered up to
  5 m off that line, so the band flew across the street gap between the houses. big_store now measures the continuous wall
  run round the shop (shopfronts.wall_run: faces within LINE_NEAR 0.35 m of the line, wall at ground floor + 1.2 m) and
  skips runs under 8 m. Other shop_front tiles had props0 triangles of 54-92 m before the fix: check all after a rerun.
- After the `lod` step a building DAE holds two geometries (near "g" and far "gf"): optimize_level.parse read the vertices
  of the first and the triangles of ALL, garbage triangles across the map for every reader that runs after lod. parse now
  takes the triangles of the first geometry only.
- facade_relief (finish step after roof_posts): the openings are flat atlas quads 3 cm in front of the wall; their relief
  (jambs, lintels, sills, open shutters) is fitted per quad from the atlas uv -> 3D affine map. One side in 15 had no wall
  within 0.12 m to tell outside from inside: fall back to the roof surface (house_extras.outward). A parapet laid on every
  flat roof also ringed low slabs in the street: skip flat roofs less than 2.4 m over the lowest wall foot near them.
- The pale grey-white patches on the lawns round houses (michi's screenshot by the water) are the terrain layer Asphalt
  (survey yards, altro_rivestimento_duro) where no mesh stands: its base colour (166 sRGB) is the lightest of the level.
  136 ha of bare Asphalt in v3.1.2, mostly the far towns the level does not build (Agno lake front, the airport, Italy),
  where it is meant as a grey town plan. Finish step bare_paved (after bare_concrete) turns only blobs (an opening of
  5x5 vertices, so terrain-only lanes stay) and short leftovers within 40 m of a building mesh into the nearest
  unpaved layer: 16.6 ha. render3d draws the terrain in layer colours, so a top view shows these patches as they are.
- facade_relief on the whole map first made 6.5 M triangles (579 MB of DAE): every relief part was a full box. Only the
  faces that can be seen now (jamb: its reveal; lintel: its underside; sill: top and underside; shutter leaf: front and
  long edges): 3.6 M, 7 min. Terrace fronts (walls 2.3-4.5 m high standing on a flat roof, no opening within 1.2 m) get
  glass or roller-shutter doors from the openings atlas: 1,420 on the map. The flat roof texture is darker (mean 0.81 ->
  0.60) with the same file names, so the built roofs' vertex colours (0.62 / old mean) stay valid.
- Patching the nightly a second time with verge_grass (2026-12-13, garden tufts as meadow kinds): the STEPS line first
  had verge_grass again, which on its own output lays 2.89 M tufts instead of 1.91 M (not idempotent, see above).
  verge_grass.lawn_summer_step only retypes the edge_lawn_* items of a level verge_grass already ran on (same 1,907,674
  items, 11 s); a full build runs verge_grass itself. Check every step in a nightly_patch STEPS line for idempotence
  against what the zip already has, not only the new ones.
- The patched v3.1.2 nightly zip grew over 2 GiB (facade_relief and the other building steps, 2026-12-13, run
  49125960164): GitHub refused the upload ("size must be less than 2147483648") and `gh release upload --clobber` had
  already DELETED the old asset, so the pre-release was left with no map and the next patch run had no input. The
  cloud cannot upload assets: the input had to come back from michi's PC or a full build. nightly_patch.yml and
  nightly_build.yml now split a zip over 2.0 GB (terrain_skin -> `<zip>_skin.zip`, a second mod) and check both parts
  are under 2 GiB before the upload. Check the size of a patched zip against the limit before anything deletes an asset.
- michi wants ONE zip ("fai tutto in una zip", 2026-12-13): the split is only a fallback now. package.py deflates at
  level 9 (was 6) and nightly_patch.yml re-deflates the whole unpacked level at -9 when the zip is over SPLIT_AT
  (2.14 GB): measured -1.7 % on skin/road/building DAEs, enough for the 2.16 GB of v3.1.2 with little margin. The
  next real saving is one index per corner in the DAE <p> arrays (-42 % of a skin file, needs a game test first).
  A patch run with STEPS "" must not pipe an empty list into `zip -@` (exit 12 "Nothing to do" under pipefail).

## Performance optimisation (branch `optimization`, thread "Ottimizzare le prestazioni del Malcantone", 2026-12-14)

- The weight is not in the textures (539 PNG, 250 Mpx, ~0.3 GB of VRAM compressed): it is collision (40.7 M triangles
  in v3.1.2, half of them the terrain skin), 10.85 GB of DAE text converted at every start, 2.74 M forest items (1.91 M
  verge tufts) and 21,016 TSStatic (12,597 Italy clutter objects one by one). Count a zip before guessing: a per-file
  scan of `<triangles count>` per node (top level, Colmesh) and the TSStatic collisionType of items.level.json.
- lod.py's skin collision with 1 m cells cut only 19 % (25.9 -> 21.0 M): the skin lattice is about one terrain square
  (1.5 m), so 1 m cells merge almost nothing, and the fringe bands (5 overlay materials over the rock) and every border
  corner of them were kept too. 2 m cells without the fringe: -70 % on a lake-shore cliff tile, collision within
  p99 0.34 m of the drawn rock beyond ROAD_KEEP (3 m: -81 %, p99 0.57 m, 5 % over 0.5 m: too rough).
- Verge tufts in clumps (verge_grass, optimisation 3): v3.1.2 sampled every outer edge on its own with
  max(round(L / 0.55), 1) points, and most edges are under a metre, so the real spacing was wider than TUFT_STEP: an even
  0.55 m along the chained edges laid 38 % more tufts. Keep the per-edge counts when resampling along chains. A "bend"
  limit of 6 cm let only a third of the runs through: the rows' own jitter across the edge is up to ~0.24 m, so test
  the clump's own tufts against the paved faces instead (as tufts() tests single ones). On the v3.1.2 zip
  (verge_grass.tufts_step, clumps the tufts already laid): 1,907,674 tufts -> 888,634 forest items (339,680 clumps of 4).

- Bare verges on the Cantonale through Magliaso (michi 2026-12-17, by Da Renato): the tufts of v3.1.2 skipped every
  terrain square touched by a wall mesh and its neighbours (bad_sq = wall_cells dilated by 1, 3 m wide): in the
  villages the survey's low garden walls and kerbs run along most road edges, so only 36 % of the meadow edges there had
  a tuft within 1 m. Now a tuft's footprint keeps WALL_CLEAR 0.15 m off the wall meshes (verge_grass.wall_points): 75 %,
  94 % within 1.5 m. On the whole map 1.91 M tufts -> 3.32 M (0.89 M -> 1.51 M forest items with the clumps).
  The optimisation 3 commit (5b62280) had also DELETED the lines of tufts() that define meadow/grassy/garden/steep/Ht:
  a full build would have died at verge_grass with a NameError, and no test saw it because the zip patch only ran
  tufts_step. Run every function a commit touches, not only the step the test workflow calls. tufts_step now lays the
  tufts again from the level's layers (idempotent) instead of clumping the old ones where they stood.
- Street objects as forest items (forest_props, optimisation 5): on v3.1.2 14,756 of the game's models (pallets, bins,
  lamps' bodies, wooden poles, benches, bus shelters) move from TSStatic to forest types `prop_<model>`; the rubbish
  bags and umbrellas (placed without collision: a forest item would collide) and the 70 lamps stretched in height (a
  forest item has one scale) stay TSStatic. Every forest reader that looks for PLANTS must skip `prop_` files (canopy,
  check_level, far_trees, understory, ambient_sounds, patch_release; render3d draws them as the model proxies), as the
  guard rails (`italy_guardrails*`). Readers that look for obstacles (lamps, fuel_stations) keep them on purpose.
- Optimisation 6 was planned as "far levels for the facade relief and the road wear" from a triangle count that ignored
  the detail sizes: facade_relief already culls its tiles at about 380 m, road_wear at 600 m, yard_wear at 450 m, the
  catenary wires at 400 m (radius * PIX_K / detail size of the top node). Read the cull distance of a shape before
  planning one. Only the roof relief (to ~900 m) was left: 600 m now. A far level for the wear overlays would z-fight
  with the clustered road far level, and the rails' bed (1.5 km) is seen from the air: both left as they are.
- Compiled shapes (compile_shapes, optimisation 7): dae2cdae/cdae from the `ticino` branch, now also in the pipeline.
  dae2cdae writes one object per shape and refuses the skin (its Colmesh-1 node is a second object): a skin tile becomes
  x.cdae (drawn levels, TSStatic collision None) + x_col.cdae (cdae.encode collision_only, the format the Ticino
  collision cells were tested with in game) under a second TSStatic, "Collision Mesh". On the local v3.1.2 extract
  (lod already run): 3,313 shapes, 8.45 GB of Collada -> 4.28 GB, 136 s with 3 workers; test_dae2cdae round trip ok on
  roads, walls, wear, relief, skin; the collision triangles match the gc geometry within 1e-5 m. Every reader of the
  level's meshes reads Collada only (check_level, render3d, all finishing steps): the step runs only with
  MAGLIASO_CDAE=1, after check_level and before package.py. Not yet loaded in the game (0.40.6).
- In-game test of v3.1.2 / opt_A / opt_B (2026-12-17, the main PC; the game there is now 0.41.0, not 0.40.6; Normal,
  1080p, cold cache, one run each): load 611 / 559 / 128 s, fps mean 9 spots 109.5 / 119.1 / 107.3 (spot 01 of v3.1.2 was a
  texture stall: compare 02-09, 114.8 / 120.0 / 107.3), private RAM peak 31.1 / 26.4 / 26.2 GB, VRAM 8.3 / 7.7 / 7.5 GB.
  A has no visible difference. B (.cdae) loads 4-5x faster but draws ~7 % slower with worse 1 % lows, shows a raised road
  slab with vertically stretched texture at spot 01 (Magliaso village) and lighter, less detailed asphalt at 02 and 07:
  dae2cdae output is not equal to the game's own conversion for the road/overlay shapes yet. Do not ship B before that is found.
- Cause of B's raised slab with vertically stretched texture: dae2cdae wrote every detail level as ONE mesh, and 66 of
  the level's shapes (roads, skin, buildings, walls) have levels over 65,535 vertices (road_m3_+03_-02 at spot 01: 73,124);
  the game draws a mesh through 16-bit indices, so the indices above wrap round to other vertices. The game's own
  conversion of the same .dae draws them right. cdae.encode_details now cuts such a level into objects of at most
  MAX_MESH_VERTS vertices (null meshes where a level has fewer parts; tangents of the whole mesh, no seam), and writes each
  material's own reflectanceMap index (encode_details wrote 0 for all, encode the index as the engine). The Ticino shapes
  were all under 65k, which is why its tests never saw it. Check a new shape writer against the vertex count of the
  BIGGEST shape of the level, not a fixture.
- Second in-game test after the 65k split (2026-12-17, same setup): A / B load 555 / 129 s, fps mean 118.5 / 117.1
  (02-09: 119.3 / 117.9; v3.1.2 114.8), private RAM peak 27.8 / 26.2 GB, VRAM 7.7 / 7.4 GB, 0 errors of the level; slab gone,
  asphalt brightness at 02 / 07 equal to v3.1.2 (43.8, 78.7; the broken B had 56.6, 97.9). B's 7 % fps loss was the broken
  meshes. Test db.json entries need the "stat" field (a hand-written entry without it logs a job error in
  core/modmanager.lua), and the game adds its own lower-case keys (magliaso_pura_opt_b) active at every start while a
  zip is in mods: check db.json again after each start.
- forest_props wrote "annotation": "PROP" on its TSForestItemData: the game knows no such annotation (22 errors
  "Requested annotation not found: 'PROP'" at load). Use only annotations the game knows (BUILDINGS, GUARD_RAIL are in
  use) or none; now none.
- A zip put in mods\ without an entry in mods/db.json is activated by the game at the next start: add test zips to
  db.json with active false. A db.json edited by a regex got a stray "}" (caught before the start): parse every json
  you write by hand before launching the game.
- Merging the v3.2 thread branches into optimization for the nightly (2026-12-17) brought their stamp files onto the
  branch, and the push started foto_ponte.yml, foto_strada.yml and foto_negozi.yml (push triggers on those stamps):
  cancelled at once. Before pushing a merge of other threads, list the workflows whose push paths the merge touches.
  photo_details failed in a local trial on a partial extract (no building shapes): a step trial needs the whole level.
- Release test of the nightly v3.2 (2026-12-17, 0.41.0): the first launch measured about 4 fps because the game window
  sat behind michi's windows, even with fpsLimitBackground off; bring the window to the front and keep it there
  (SetWindowPos topmost + SetForegroundWindow) before measuring, or the 5-minute test takes 13. Result: load 135 s
  (v3.1.2 611 s), 118.6 fps at 4 spots, private 27.8 GB / working set 20.7 GB (2.35 M forest items with the new verge
  tufts, opt_B 1.73 M: +1.6 GB), VRAM 7.2 GB, 0 level errors. The release reused the day's in-game shots of the threads.
- Optimisation 8 (DDS) was cut down: the level's textures are 539 PNG, 250 Mpx (~0.3 GB of VRAM), and the only
  converter here (Pillow 13) writes BC1/BC3 without mipmaps and no BC5/BC7: hand-built mip chains in a coarser encoder
  than the game's, and the right format per map kind (normal, roughness, sRGB colour) unverified in game, for a few
  seconds of load. Not done; only the one texture the game refused (16 x 448 bollard sleeve, the only non-power-of-two
  PNG of the zip) is now 16 x 512 (islands.bollard_png; islands.bollard_texture_step for a built level). Measure the
  texture conversion in beamng.log of a cold load before taking DDS up again.

## Speed cameras (radars.py + beamng/mod, thread "Aggiungere i radar con multe svizzere", 2026-12-17)

- The police do not publish where Ticino's radars stand, and the OSM extract's 9 `highway=speed_camera` nodes are all
  in Italy (Lavena Ponte Tresa, SS344) but one on the A2 outside the level: the sites are villages where the Polizia
  cantonale lists checks most weeks (dati/radars.json), placed by rule on a straight of the main road.
- First placement put boxes on yards and verges: at Caslano (and Agno) the box stood in a GAP of a roadside wall on the
  grass, i.e. in a drive. parking.Ground reads roads/surfaces only; since v3.1 the raised pavements are in
  roads/sidewalks, so "is it on a pavement" needs those faces. Now three passes: pavement, other paved ground, verge
  (verge: VERGE_CLEAR 3 m from any wall or building). Check placements in render3d, not only by counts.
- The game's Lua for a mod: `scripts/<name>/modScript.lua` (load + setExtensionUnloadMode) beside levels/, extension in
  lua/ge/extensions/magliaso/radar.lua (name magliaso_radar). package.py now zips lua/ge/extensions/magliaso/ and
  scripts/magliaso_*/ only, so test scripts left in a user folder never get in. NOT yet run in the game: the APIs
  (Engine.Audio.playOnce with a file path, createScreenshotTracked's file name, imguiUtils.texObj on a screenshot,
  im.PushStyleColor2/PushStyleVar1/2, SpotLight setLightEnabled) are from the repo's own test scripts and forum posts;
  every call is in a pcall and logs once ("magliaso_radar" in beamng.log) when it fails.
- The sanction logic (M.sanction) was checked in the cloud with lupa (Lua in Python) on 15 cases of the law tables.
- First in-game test (2026-12-17, BeamNG 0.41.0, v3.1.2 + an unpacked test mod, beamng/verifica/radar/test_mod): the boxes,
  lights, radars.json, the extension and the console test worked, no NO-MATERIAL. Three lessons: (1) in 0.41 the vehicle
  Lua has no `obj:getRefNodeId()` ("attempt to call method 'getRefNodeId'"): push a car with
  `obj:applyClusterVelocityScaleAdd(...)` either (second run: "attempt to call method 'applyClusterVelocityScaleAdd'"):
  the runner now tries the GE object's method and else lets the AI drive the car through the gate
  (ai.driveUsingPath with map.findClosestRoad nodes, routeSpeedMode 'set'). (2)
  createScreenshotTracked does NOT capture the imgui overlay: the pop-up and the screen flash are in no game screenshot;
  check imgui with a log line from the draw code ("pop-up drawn, photo shown" came in run 2). ffmpeg gdigrab of the
  game window under Direct3D12 records black + the taskbar (GDI cannot read a D3D12 window): no frames. (3) The
  first "radar photo" was a screenshot of the player's own view (no car in it): the extension now moves the camera to
  the lens for 5 frames, shoots, and gives the camera back. The lens at box + 0.3 m, 1.95 m up stood inside the box
  (half the photo was the box wall and its black inside) and the game UI was in the photo: now 0.6 m in front, 2.15 m
  up, UI hidden for those frames, and with no car within 80 m it looks along the lane. Run 3: five real triggers, photos
  of the car from the box (sharp, at night lit by the flash), but the UI was still in them: ui_visibility.set(false)
  takes effect 1-2 frames later, so the shot is taken on the 4th frame (SHOT_STEP). The GE vehicle object still has
  applyClusterVelocityScaleAdd(getRefNodeId(), ...): that push worked; the AI at 100 km/h in the village rolled the car. Also seen: thousands of ForestData::_readV4IntoBuffer
  warnings 20 s after the start fill beamng.log over its 15,000 line limit, which cuts the loading log (map issue, not radar).
  Run 4: only the FIRST radar photo was free of the UI. ui_visibility (lua/ge/extensions/ui/visibility.lua, 0.41) sends the
  CEF event only when its stored state changes and set() also disables imgui; the tracked screenshot is written frames
  after the request, and the UI came back 3 frames after it. radar.lua now keeps the camera and the hidden UI until the
  picture file exists (SHOT_WAIT 120 frames at most) and flips the CEF state through true when it is stale. Read a game
  extension's source (loose in <install>/lua/ge/extensions) before guessing how it behaves.
  Run 5: still the UI in 3 photos of 5 (the two clean ones had nothing in common the code could see). The camera switch
  was dropped for the game's own off-screen render view (render_renderViews.takeScreenshot, used by the thumbnail
  creator: own camera matrix, fov, resolution, saveToDisk in a job): only the 3D scene, and the player's camera never
  moves. createScreenshot2 (C++) grabs the main frame with whatever UI is on it, and the game's doScreenshot drops a
  request while captureInProgress.
  Run 6 (render view): all 5 photos free of UI (960x540 png), no errors. Recording the pop-up: ffmpeg ddagrab works with
  D3D12 (gdigrab does not), but a Windows notification ("Notification Suggestions", NVIDIA app) sat over the game in the
  first frame and the recording was deleted twice: ask michi to close notifications before a screen recording.
  Run 7 (recording of the top 2560x1120 of the window, clear of the notification): the pop-up shows the photo, day and
  night, readable; imgui's font has no accented letters ("VELOCITA"): write a' etc. The white screen flash was never
  seen: the render view stalls the game 0.4-0.9 s while it saves (1920x1080 halved) and the 0.3 s flash fell inside the
  stall. Now 1280x720 without downscale, and the screen flash waits for the photo's callback (FLASH_WAIT 1.5 s).
  An RC session started run 7 on its own from michi's message while the PC was assigned to another thread, which had
  set up db.json and its own unpacked mod: check with the coordinator before every game start, never only with michi.
  Run 8 (9c5958d): stall down to 0.44-0.46 s at 1280x720, accents fine, photos clean, but the screen flash still never
  showed: the first frame after the callback carries the whole stall in dt, so flashT jumped past the 0.3 s fade before
  anything was drawn. Clamp dt in any effect that starts right after a stall. The CEF UI (minimap, speedo) vanishes for
  the ~0.45 s of the save: render_renderViews hides CEF and imgui itself. On start the game ADDED lowercase db.json
  entries for zips in mods (magliaso_pura_opt_a/opt_b/opt_b_skin) and made them ACTIVE although the capitalised entries
  were off: a test with other zips lying in mods may run with them loaded; check db.json after the game started too.
  The RC permission check refused rewriting db.json at the end; restoring it byte for byte from the backup was allowed.
  Run 9 (6a0bcd1, optimization variant B, load 123 s while recording): stall 0.2-0.3 s, but still no white on the
  screen (mean brightness +4 at most, day and night) although the flash code ran: it is what turns the box light off,
  and that light went off on time. So the imgui window itself was never seen; the dt clamp was not the (only) cause.
  Next: explicit window size, no NoBringToFrontOnFocus, a "flash drawn" log line per flash. Do not change a visual
  effect twice without a log line that tells "not drawn" from "drawn but not seen".
  Run 10 (b33ba5c, load 116 s): the log line came for every trigger ("flash drawn: alpha 0.35, 2560x1369, begin
  true", 20 ms before the pop-up), stall 0.1-0.2 s, but again no white in the recording, day or night (brightness only
  falls a little as the dark pop-up comes in). In the first two frames of the pop-up the CEF UI is still hidden and
  the pop-up shows empty and light blue. So a full-screen imgui window with a pushed WindowBg colour is drawn but
  never reaches the screen in BeamNG 0.41; the pop-up (default colours, StyleVar_Alpha) does. Not solved after three
  tries: the box's SpotLight is the flash that shows (at night). michi chose to keep only that light: the screen
  white was removed from radar.lua (2026-12-17).
## Magliaso bridges from the photos (thread "Rifare il ponte di Magliaso dalle foto", 2026-12-17)

- The two Magliasina bridges by Da Renato had 1 m concrete parapets on both decks: the real Cantonale deck has concrete
  edge beams with galvanised vertical-bar railings and a raised pavement (1.8 m west, 1.1 m east), and the old bridge
  (TLM seg 2014) is a riveted iron lattice truss (two trusses 6.5 m apart, 1.6 m high) on granite corner pillars.
  Finish step ponte_magliaso (data dati/ponte_magliaso.json, hand-measured on ortho 2024 + LiDAR + Mapillary photos)
  removes the mp_bridge_parapet faces within 2.5 m of the decks and builds railings, pavements, truss and pillars. The
  asphalt tops were kept: against LiDAR the deck is within -0.16..+0.23 m (p5..p95), no step. Not idempotent (refuses
  a second run). Not done yet: the granite-paved river bed and banks under the bridges.
- foto_ponte.yml first failed at the release step: `gh release` run after `cd $RUNNER_TEMP` is outside the checkout
  ("not a git repository"): set GH_REPO. `gh api releases/tags/<tag>` gives 404 for a DRAFT release: list the
  releases and pick by tag_name.
- michi's review of the first renders and of the in-game shots (opt_A, without the step): (1) CUT_NEAR 2.5 m left
  stubs of the old parapets standing alone (they reach 3.8 m out): 4.5 m. (2) Between the two decks the survey walls of
  the banks were U and S shaped stubs in the river bed, and the survey paving down the banks (mp_sidewalk 296-298.7 m)
  showed as white teeth over the water: the step now clears walls_m3 in the gap and paving/skirts under LOW_Z under
  the decks, and builds the channel (granite slab bed under the water, upright stone banks at both ends of the gap,
  paved landings at road level with railings). Render the in-game shot's pose before saying a step "covers" it: the
  first renders were all from outside the gap and never showed the U walls.
- In-game test on B (2026-12-17): the overlay reached the PC through the branch (gh api contents with Accept raw, md5
  checked); after stop_remote_control the folder tools were denied again (third time), so the shots stayed on michi's
  Desktop (ponte_test_B.zip). Next time have the RC session itself commit the shots (small JPGs) to the thread branch
  through gh api, or ask michi for his yes to that before the test, so they reach the cloud without him. (3) Signs: 3 poles of props_poles stood
  on the asphalt of the roundabout entry, one inside the AI lane: poles on mp_road_asphalt (no island or pavement over
  it) nearer than SIGN_CLEAR to an AI road's edge go, within SIGN_R of the bridges. A grey round sign in a shot can be
  the BACK of a sign (the _back materials are plain grey): check which way it faces before calling it a texture bug.
- The "gravel patches" on the asphalt by the NE pillar of the in-game test were stone tops of survey walls (walls_m3)
  coming up through the asphalt just outside the gap polygon: the wall cut now also takes wall triangles within
  CUT_NEAR whose middle lies on mp_road_asphalt and stand less than 0.6 m over it (+71 triangles).
## Details from the street photos (thread "Aggiungere dettagli realistici dalle foto stradali", 2026-12-17)

- Google Street View bulk download declined again (ToS), YouTube road-trip videos too (copyright): 346 Mapillary photos,
  one every 80 m (street_sample.py, foto_strada.yml -> DRAFT release foto-strada, CC BY-SA, never in git).
- render3d drew the verge tufts (forest `edge_*`, 0.9 M clumps) as 10 m trees: every road view had a wall of trunks
  along both edges and looked like a level bug. render3d now skips `edge_*` and sizes `skin_*` bushes by their model.
- The cantonale Ponte Tresa - Caslano - Magliaso - Agno had no lamp within 45 m over long stretches although the photos
  show one every 30-35 m: lamps.py lights only "villages" (6 buildings within 45 m), and the cantonale through Caslano
  has 2-3 there (houses set back), plus it skips the panorama route expecting measured lamps. photo_details lights main
  roads (drivability 1, 6 m+) where 8 buildings stand within 80 m: 77 lamps. 178 tries found no free spot (walls,
  rail, fences right at the edge): check the rest in game.
- 124 of the 277 OSM guideposts lie more than 1 km from any AI road (beyond the level's area); a first test "60 m from
  a road or on a road mesh" also threw out 71 real ones on forest paths.
- Running photo_details while two render3d processes ran: the OOM killer took a render's Chrome. Stop (SIGSTOP) the
  renders while a step loads all the road/building faces (~4 GB).
- The first in-game overlay (the files a step changed on a cp -al copy, `find -links 1 | tee list | head`) held only 59 of
  99 files: `head` closed the pipe and `tee` stopped writing the list, so the guideposts' items and materials and the
  lamps were missing. Never cut a pipe that also writes a file; count the list before zipping it.

- In-game test of photo_details (2026-12-17, 0.41.0, opt_A + overlay): every guidepost plate read MIRRORED, and render3d
  showed it too at the game's pose: the before/after renders had been taken from the side where it happened to look
  right. The face seen from +nrm must take u running against s. Check text on a mesh from BOTH sides before handing it.
- Two sessions used the game at once: the radar thread started BeamNG with its own runner while the RC session of this
  thread had set db.json (opt_A + overlay), and the radar test ran with opt_A, opt_B and opt_B_skin all active (the game
  had added three lower-case duplicates to db.json) plus the overlay. Before touching db.json or starting the game, check
  no BeamNG is running and ask the coordinator whether another thread is about to start it.
- The game shot of guidepost 085 showed a yellow bus-stop sign on the same spot; no object of opt_A stands within 6 m
  (props, forest items, every merged shape checked): it came from another mod active during the test. Check db.json
  before blaming a placement.
- Ristorante Da Renato (da_renato.py, michi's 3 photos): the OSM name is "Da Renata" ON PURPOSE in the level (shopfronts
  parody_name turns one vowel of every independent name); michi asked for the real name here. The step cuts the old
  pieces out of the merged building DAEs by triangle centroid (every geometry, also lod's far one) and adds a hand-made
  shape. First run put the whole mesh 300 m off: MeshBuilder.write_dae subtracts the origin itself (again, see Landmarks).
  The old sloping canopy over the wing reached 306.4 m: a cut "under 305.5" left its upper strip floating over the new
  flat roof (and retagged to tiles); cut everything in front of the house's wall line up to the eaves.
- The Da Renato wing's flat roof was first the plaster texture tinted grey, with no edge: from above (michi: "il tetto è
  un po' una merda") it read as a bare concrete slab. A flat roof needs a roofing texture (gravel/membrane), a raised
  coping round the edge and a few roof units. Overlays for an in-game test built on a cp -al chain (A -> P2 -> R2): the
  files a step changed are those whose inode differs from the base level's, not `-links 1` (the earlier step's files
  are shared by two copies and have 2 links).
- In-game shots of Da Renato (2026-12-17, RC, opt_A + overlay): cameras at "terrain + 1.7 m" ended in the Magliasina
  under the bridge (terrain ~294, car park mesh ~300): near bridges and car parks take z from the meshes or fix it by hand.
  The gravel roof (t_renato_roof, tile 3 m) read from above as a flat light grey slab: too light and too fine to show at
  distance. A first cold load of a level overlay took ~9 min, later loads ~2 min. gh api PUT from bash failed with
  "Problems parsing JSON" when the sha of a file that does not exist yet was empty: upload with a script that omits sha.

## McDonald's, Denner, Coop Pronto at Magliaso (negozi_magliaso.py, thread "Modellare Denner, Coop e McDonald's", 2026-12-17)

- Photos: site_photos.py run by foto_negozi.yml (push on beamng/verifica/negozi/stamp.txt) -> DRAFT release foto-negozi
  (34 Mapillary photos 2016-2021 + SWISSIMAGE crop; Panoramax had none here). Never in git (CC BY-SA).
- The step reuses da_renato's Mesh/Atlas/rewrite_dae in its own frame (O 1600,-760, azimuth 35.2 deg). da_renato.Mesh.face
  and poly_flat use da_renato's module globals W/T/N: a new frame must override both in a subclass, or every face lands at
  Da Renato. The frame is left-handed (u along T, v along N): a sign's "right" vector per facing is in RIGHT; checked
  from both sides in the renders (flags, pylon, box signs, roof letters all read right).
- Flag text drawn at the panel's full font size ran off the banner ("McDonne"): long words need a smaller font.
- render3d reads only Collada, so renders of the shops are on variant A even though michi wants B as the test base: for an
  in-game overlay on B the cut building shapes (bld_+06_-03, relief_*, shop_*) need their .cdae, or B's old .cdae wins.

## Fuel stations at Magliaso (distributori_magliaso.py, thread "Modellare i distributori di Magliaso", 2026-12-18)

- The AVIA (Pit Stop bar), the Eni (Via Cantonale 23) and the ANFRA with the tyre shop Planet Gomme were never fuel
  stations in the level: none of them is amenity=fuel in OSM (the Eni has only its charging point), and fuel_stations.py
  builds from that tag alone. Their canopies were the survey's bare slabs on roof_posts' posts. Before calling a
  station "missing a detail", check whether the level knows it is a station at all (props/fuel, facilities.json).
- Photos: own workflow foto_distributori.yml -> DRAFT release foto-distributori (one zip per workflow: foto_negozi.yml
  would have overwritten the shops' zip).
- da_renato.Atlas packs in the order the cells are drawn: with big totem faces a 4096 atlas ran out of rows and the
  ANFRO totem's lower half showed the AVYA box from the next cell. The step packs tallest first and raises when full.
- rend.py-style scratch renders take the LEVEL folder (.../levels/magliaso_pura), not the extracted zip root
  (IndexError on the TerrainBlock).
## The houses round Da Renato (fila_renato.py, thread "Modellare la fila di case di Da Renato", 2026-12-18)

- render3d cannot read the v3.2 release level: it ships .cdae (binary) and only 50 .dae, and render3d failed with a
  UnicodeDecodeError. Render on optimization variant A (opt_A.zip, Collada) instead; an in-game overlay on B must ship
  the .cdae of every cut building shape.
- A finishing step takes the folder that CONTAINS `levels/` as root, not the level folder (KeyError otherwise).
- The terrain block is in main/MissionGroup/level_objects/terrain/items.level.json, and theTerrain.terrain.json has no
  "size": take sqrt(heightMapSize).
- Mapillary 2012 photos here have poses and headings off by metres and tens of degrees: tell which house a photo shows
  from the 2019 sequences first.
- Text on a facade read mirrored again in the first renders (every wall of these outlines runs so that u goes right to
  left seen from the street): Frame.mirror flips the atlas uvs. Check signs in a render before handing them over.
- Eave fascias that rose 12 cm over the wall top poked out of the survey roofs at the hips as brown slanted lines:
  keep soffit and fascia under the eaves.
- michi 2026-12-18: EVERY company name in the level must be a parody, never the real one (also the hand-made steps):
  Da Renato is now "DA RENATA" again (da_renato.py, the real name of 2026-12-17 is withdrawn), the Focacceria
  "Focaccerio Siciliana" with a made-up phone number, the beer and lottery boards FELDSCHLÖSSCHIN / SWISSLAS.
  Use shopfronts.parody_name for a new sign and check every text of an atlas for real brands and phone numbers.
## Buildings round the McDonald's (edifici_mcd.py, thread "Modellare gli edifici mancanti vicino al McDonald's", 2026-12-18)

- The v3.2 release ships .cdae only: render3d (Collada only) died on it with a UnicodeDecodeError. For cloud renders,
  rebuild a .dae base: the v3.1.2 zip + the steps of nightly_v32's STEPS_A up to the one you need (lod, ponte_magliaso,
  photo_details, da_renato, negozi_magliaso: about 6 min), then cp -al that folder for the "after".
- Mapillary GPS poses are metres off: cameras put at a photo's x, y stood inside the roadside trees, or past the house
  they show. Shift them onto the carriageway (across the road direction) before rendering a comparison.
- The rustico (annex at 1610,-794): the survey drew it as a hipped slab roof across the house's axis; the first
  version of the step put the ridge along the long axis and the photo did not match (the wall seen in the photo was
  the road side, its top rising only by perspective). Read which face a photo shows from the frame: work out the
  camera's u, v in the building's frame and the road's bearing against T and N before choosing ridge directions.
- A new finish step can use the level's own building materials (bld_roof_coppi takes vertex colours as multipliers of
  its texture mean, 156/147/139) so a hand-made roof looks like the map's roofs.
- Buildings hidden from the Cantonale (the grey shed behind McDonald's at 1578,-764, the blocks behind the Coop) have
  no street photo in foto-negozi / foto-edifici-mc: only the orthophoto.
  michi chose to model them from the orthophoto anyway (shed: one corrugated roof, garage doors on the forecourt; the
  three blocks: survey outlines and roof heights, white render, window rhythm, glass balconies on the garden sides).
- The blocks' drum (a circle from shapely buffer) has 128 facets of 0.34 m: a window "on every third facet" still
  overlapped into a continuous glass band. Space openings on a round wall by distance (every 2.4 m), not by facet.
- A cut buffer of 0.8 m round a block left the old balconies and their flower boxes (house_extras) standing 1-1.5 m
  out from the walls: 1.8 m for blocks with balconies.
## Houses along the Cantonale in Pura (pura_cantonale.py, thread "Modellare le case lungo la strada a Pura", 2026-12-18)

- The v3.2 release zips hold .cdae only: renders of a level need the .dae of optimization variant A
  (magliaso_pura_opt_A.zip on the pre-release optimization-test).
- The Mapillary photos of Pura stand about 8 m north of where they were taken and their compass is off by 10-20 deg:
  cameras at the photo pose saw the wrong houses. Place render cameras by hand on the road (z from the road line).
- The dressing of the other shapes (house_details, relief) is cut under the house's lowest roof: the building shapes
  must be read first, or the roof heights are unknown and the roof dressing goes too.
- Region polygons of neighbouring houses must be valid (no crossing edges): an invalid one stopped the step in
  shapely.unary_union ("side location conflict"). Check shapely.Polygon(region).is_valid before a run.
- A tall text banner (0.55 x 3.4 m) became a 600 x 3,709 px atlas cell: the shelf packer started the next row below
  the 4096 px atlas and every later cell (the black "Osteria MILO" board) showed pieces of windows. Tall panels are now
  capped at 900 px and textures() refuses an atlas that runs over.
- The white house with painted quoins south of Osteria Milo (2019 photos) is in neither swissBUILDINGS3D nor the 2024
  orthophoto (a car park there now): not built.
- The garage block in front of the tan house (h28n) stood in the level as roadside walls (rwalls_) and a survey wall:
  the new solid box covers them; the stone base under the billboard is the rwall's north end.

- The outward side of a facade comes from the region's centroid: for a thin region (only the front walls of a big
  block, the white house h10) the centroid lies on the wall line, the dressing went on the inside and the front came out
  bare. Such a facade gives "out" in the spec. Check every facade in a render from the street, not only the first one.
- A house of several parts (grey block annex + orange house, stone barn + white house) takes "zones" (tone or stone by
  the wall triangle's centroid). Shared walls of two parts lie on the same line and cannot be told apart by centroid:
  draw the zone edge just inside the part whose walls must keep their colour.
- Facades that are not one plane (two wall pieces 0.2-0.4 m apart along one line, h4s/h4n at the north junction): the
  snap took the area-weighted mean of the pieces, the line ended 0.1-0.2 m inside the outer piece and every window there
  vanished into the plaster (only the sills showed). Items now stand on the outermost wall piece at their own u
  (Facade.wall). A garage block built in front of a wall with the "box" item must use "flat": true on that facade, or
  the box follows the pieces and covers the doors on its front.
- The level's yellow house over the stone wall at the north junction (h9b) was drawn as a stone facade (facades.py
  stone look); the photos show yellow plaster.
- The old dressing (relief_f shutters, house_extras balconies) was cut only up to the LOWEST roof of a house region:
  the orange house with a low annex (h17n) kept the old louvred shutters, a door frame and a balcony slab of its upper
  floors over the annex roof, overlapping the new ones (michi: "è orribile"). Now each triangle is cut up to the highest
  roof surface within ROOF_NEAR 1.5 m above it (roof_raster); 300 more triangles went on the other houses too (k4s
  had doubled shutters). The annex zone also reached 5 cm onto the orange wall line and painted a grey patch on it: keep
  a zone edge 0.5 m inside the part, not on the shared wall line. Render a house from two clear poses (no tree in
  front) before sending it: the sheet's photo pose hid the corner behind a tree.
- michi 2026-12-18: every business name on a sign must be a parody, never the real name. Osteria Milo's signs read
  MILA (shopfronts.parody_name gives the same). Generic words (Latte, BIRRA, LA GRIGLIERIA, POLLO AL CESTELLO, the
  game billboard's slogan) stay. Check every text item of a new hand-made house against this before rendering.
## FLP station of Ponte Tresa by hand (stazione_ponte_tresa.py, thread "Modellare a mano altre case", 2026-12-18)

- The station was missing: the survey's deck (SOSF riparo) over the four tracks is solid in the DTM (LiDAR ground
  under a roof is its top), so the level had a 5.6 m block of terrain dressed in steep skin and the rails ended 45 m
  before their buffers. Any roofed structure over a road or track (decks, car parks over tracks) is a block in the
  DTM: look for SOSF 'riparo' over TLM lines before trusting the terrain there.
- Carving a pit next to ground that stays high leaves the terrain squares across the edge as sloped wedges up to the
  full height. Carve the vertices up to 2.2 m (one square's diagonal) BEHIND the wall face too, and lay the slab 4.5 m
  over the band behind: every sloped triangle then lies behind the wall and under the slab.
- da_renato.Mesh-style frames: in a right-handed frame (N = T turned +90 deg) a sign facing `out` has its right edge at
  out turned +90 deg (the first version had -90 and the FLP sign read mirrored). Check text from the facing side.
- The photo poses at the square ended inside a survey building in the level (the poses are metres off): render the
  station from the lane and from the tracks instead.
## Tresa Bay Hotel at Ponte Tresa (tresa_bay.py, thread "Modellare il Tresa Bay Hotel", 2026-12-18)

- Photos: foto_tresa_bay.yml (push on beamng/verifica/tresa_bay/stamp.txt) -> DRAFT release foto-tresa-bay (25 Mapillary
  photos + ortho crop). Its Commons search first crashed the run: the API answered something that was not JSON
  (JSONDecodeError); read Commons answers through a tolerant helper and never let them stop the job. The 6 Commons files
  near the site were all unrelated.
- The v3.2 release zip holds .cdae shapes (4,242 .cdae, 50 .dae): a step trial or a render3d view needs Collada, so
  trials of a finish step run on the extracted v3.1.2 zip (.dae).
- da_renato.Atlas is 2048 px by default and put() never checks the bottom: a 2,600 px tall cell (the hotel's vertical
  letters) ran off the canvas, and every cell placed after it got uvs outside 0..1 (railings drawn as white slabs,
  "EL" and window pieces in the letters). Size the atlas for the tallest cell (dr.Atlas(4096)) and look at the atlas
  PNG itself after any change to its cells.
- The first version wore the real names (as Da Renato): michi, 2026-12-18: "tutti i nomi delle aziende devono essere
  parodie". The step now takes shopfronts.parody_name of the OSM names (TRESO BAY HOTEL, BAIO); the Cerutti coffee brand
  on the pylon is replaced by "CAFFÈ · BAR". Every hand-made building step must use parody names for companies.
  shopfronts.HANDMADE skips n302383759, n5686249422.
## Ponte Tresa lakefront by hand (lungolago_ponte_tresa.py, thread "Modellare il lungolago di Ponte Tresa", 2026-12-18)

- Ponte Tresa centre IS in the level: area.polygon() takes Via Lugano from the FLP station to the customs and the whole
  Swiss old town (a project note said "outside the level area"; it was wrong for the lakefront). Check area.py first.
- Photos: foto_lungolago.yml (push on beamng/verifica/lungolago/stamp.txt, one "X Y R" site per line) -> DRAFT release
  foto-lungolago (64 Mapillary photos 2016-2017 + ortho crops). The v3.2 release is variant B (.cdae only): a DAE step
  is tried on opt_A (optimization-test pre-release), never on the release zip.
- Render cameras at Mapillary PANORAMA poses in the narrow lanes ended inside buildings (pano GPS off by metres); the
  2016 dashcam frames on Via Lugano are on the road. For a facade check, frontal views from the measured wall plane
  (camera on the wall's normal, 10-25 m out) show far more than the photo poses.
- Wall planes found by clustering every wall triangle of the block merged distant faces: measure each facade locally
  (triangles within 1.2 m of a hand-given line, normal within 14 deg, area-weighted median offset).
- The ground in front of a facade from the paved faces only: where the front is a lawn no face was found and the
  wall foot (z0, often 3 m under the street, the buildings sit in the ground) was taken as ground: a whole ground
  floor under the street. Search 1.5 / 3 / 5 / 8 m out before falling back.
- Window rows placed by fixed storey heights stood over the eaves on lower houses (rows floating over the roof):
  every module now checks it fits under the measured wall top and inside the wall's ends.
- A sign board with z1 < z0 (a low shop whose top is under the planned sign) draws its texture upside down.
- The step's sign atlas (2048 px) overflowed with a 760 px poster and screen: cells past the bottom wrap to the top of
  the texture and show other signs ("Bar Sa", "U", "Ce" on the screen). textures() asserts the atlas is not full.
- Openings drawn 1 cm in front of the skin were hidden by the rusticated ground floor standing 12 cm out of it: put
  them on the face they are seen on (arched/arch take base = SKIN + RUSTIC).
- michi 2026-12-18: EVERY business name is a parody, also generic ones: shopfronts.parody_name leaves common words
  ("Centro") as they are, so the step turns those itself (turned()). The Segafreddo umbrellas of street_life (Italy's
  model, real brand) are still in the level here and elsewhere.
## Hotel Villa del Sole, Ponte Tresa (hotel_sole.py, thread "Modellare l'Hotel Villa del Sole", 2026-12-18)

- No open street photo of Via Purasca in front of the hotel: Mapillary 0 within 250 m (29 within 400 m, none facing it),
  Panoramax only one far shot from Italy, KartaView failed on GitHub (SSL hostname mismatch on api.openstreetcam.org),
  Commons gave 5 low-res swisstopo aerials. The step is laid out from the 2024 orthophoto and the survey alone.
- Solar panels from the orthophoto: a dark-pixel test caught the roof's shadows, not the modules. A colour test works
  (blue over red: wing b-r >= 16, tiled roof b-(r+g)/2 >= 8 and lum < 170, on the eroded roof outline, then close/open).
- A new terrace over the slope: the terrain skin's rock (skin_1536_4096) under it stood up through the pool as grey fins:
  cut the skin under any new deck (rewrite_dae over level_objects/terrain_skin, every geometry).
- Terrain under a basin: every vertex within a square DIAGONAL (2.12 m, used 2.3) of the basin must go under its floor,
  also those under the next building; with 1.6 m the squares from the wing's ground came through the side wall.
- Ground against a retaining wall on a slope (1 m per square): whatever height the inside vertices take, the squares
  across the face show a row of teeth (inside at the deck: green teeth up the wall; inside at the ground 2.3 m out: the
  same, inverted). Setting one square out and one in to one height along the wall (median of the outside vertices over
  4.5 m) made the foot line straight.
- render3d's coarse far terrain (lowered only 1 m) draws grey triangles inside a basin dug under the ground: not in the
  game. Lower it more for such views (monkeypatch _terrain's `lower`, rend/views2.py of the thread).
- Lounger heights: the helper took absolute z and the caller subtracted z again (loungers 328 m under the deck).
- Render cameras with z from the terrain on Via Purasca ended inside the road's stone wall and in a bank: the road runs
  in a cut; give road cameras a hand-set height over the wall.
## Caslano FLP stop, Migros and Posta (caslano_flp.py, thread "Modellare la fermata FLP di Caslano", 2026-12-18)

- Open photos are sparse here: Mapillary has only 14 photos of 2016 along Via Cantonale (the Migros not in view),
  Panoramax none, Commons geosearch only milestones. site_photos.py now also searches Commons by text (argv[5],
  terms split by "|": found the FLP train and old station photos, nothing of the shop) and tries KartaView
  (api.openstreetcam.org has a certificate for another name, api.kartaview.org answered 0 photos). The model was made
  from the orthophoto and the survey roofs (bld_m3_+01_-05: main roof 294 m, canopy strip 292, annex 293); ask michi
  for phone photos early when a site has none.
- caslano_flp.Mesh subclasses da_renato.Mesh like negozi_magliaso, and must override every helper that uses
  da_renato's frame globals: prism() was missing at first (AttributeError) and would otherwise land at Da Renato.
- Clear glass with translucentBlendOp PreMulAlpha drew too dark: LerpAlpha.
- michi (2026-12-18): EVERY company name in the level is a parody, never the real one (the bar "Amore di" became
  "Caffè Amare"; FLP is "FLAP" wherever a railway name is written). OSM has two post offices in Caslano 470 m apart
  (n5686249443 "La Posta" by the Migros, with opening hours; n3928701143 "Posta" by the Raiffeisen, coop_caslano.py):
  each thread models its own, and only one of them is likely still open.
## Coop, Raiffeisen and post office of Caslano (coop_caslano.py, thread "Modellare Coop e Raiffeisen di Caslano", 2026-12-18)

- No open street photo of Caslano centre: Mapillary/Panoramax had 0 photos looking at the site within 400 m, Commons
  only lake/church views, KartaView's api.openstreetcam.org failed with an SSL host name mismatch
  (commons_photos.py, foto_coop_caslano.yml). Modelled from the level's roofs + orthophoto + GWR + OSM.
- site_photos.ortho's SWISSIMAGE crop of this site sat about 27 m east / 1 m south of the level coordinates (matched on
  the zebra crossings and the dark bank roof): check the offset before reading positions off an ortho crop.
- The building walls are single triangles from the foot to the eaves (274.98-296.63 m on the Coop block): a
  ground-floor cut by centroid cannot work. coop_caslano.rewrite_dae gives the cut rule all three corners and the
  material: shop fronts cut only openings/plinth/relief under the ground-floor height, the new fronts stand in front.
- The long slanting bar over the Coop (store roof up to the 5-storey roof) and slanted copings over the bank were
  facade_relief parapet triangles (relief_r_*, >6 m long, >1.2 m rise): cut there; other sites may have them too.
- bng.LevelWriter REMOVES every file the step does not write: a step must writestr every file it keeps (a first
  draft wrote only the changed ones). shapely.box takes xmin ymin xmax ymax (a probe with another order drew garbage).
- michi 2026-12-18: every company name in the level is a parody, also small print (cash machine "Bankomatt").
## Municipio and Piazza Lago of Caslano (municipio_caslano.py, thread "Modellare il municipio e la piazza di Caslano", 2026-12-18)

- Mapillary and Panoramax had 0 photos within 250 m of Caslano's core (other Caslano threads too): site_photos.py now
  also searches Wikimedia Commons (geosearch + title words from COMMONS_SEARCH). It found the lake square from the air
  ("Aerial view of Caslano (3).jpg", CC BY 4.0) and the church, nothing of the Municipio: its facades are a reconstruction.
- The Municipio is at Via Chiesa 1 (GWR 11137352, beside San Cristoforo), not on the lake: Piazza Lago is a separate place.
- The v3.2 release zip holds only .cdae: develop and render a step on the v3.1.2 zip (.dae), the base nightly_v32 patches.
- Mesh.prism first wound its rings the wrong way (`if area > 0` reversed a CCW ring): every wall faced inward and the
  front facade was invisible. A vertex colour is a MULTIPLIER of the texture: a hedge given its real colour (70,96,52)
  on a green texture came out black. Render a new step from outside AND check the colours before handing it over.
- The step runs on the folder ABOVE `levels/` (root), not on levels/magliaso_pura (KeyError on items.level.json).
## Osteria del Battello, Caslano lake front (battello.py, thread "Modellare l'Osteria Battello di Caslano", 2026-12-18)

- Mapillary and Panoramax have NO photo of Caslano's lake front core (0 within 260 m of 1163,-2400): site_photos.py now
  also reads Wikimedia Commons (SITE_COMMONS=1 geosearch, SITE_COMMONS_SEARCH=<text> full-text search). The text search
  answered `cirrussearch-too-busy-error` once and returned nothing silently: it now prints the count and the error.
  The only useful photo was a 2009 panorama (com_5954071, F. Piraneo G., CC BY 3.0); the rest are lake views.
  The Caslano municipio thread added its own Commons reader to site_photos.py on another branch: keep only one at merge.
- The released v3.2 holds only .cdae (no Collada): render3d and the finish steps need the v3.1.2 zip as the base for
  cloud renders. An in-game overlay on B must ship .cdae for the building shapes the step cuts.
- Sign text in an atlas cell: DejaVuSerif-Bold 92 px was wider than the 1000 px cell and clipped, and the letter quad
  reached over the shutters beside it. Measure the text width (font.getbbox) against the cell and keep the quad
  between the windows it sits between.
- The Osteria Debarcadero (Piazza Lago 13) is in no OSM tag and no Mapillary photo: its place came from the address
  (a restaurant listing) and a drone photo on Commons ("Aerial view of Caslano (3)", Beat Ruest, CC BY 4.0), found only
  by the Commons text search "Caslano" (60 files; "Caslano lago" had found nothing, "too busy" twice).
- A second site in one step: battello.set_frame() switches the frame W()/frame()/gz()/top() work in; every reader of
  the frame (cut rules too) must set its own frame first. The pavilion's corners were first listed clockwise: with
  v = right of the edge its walls faced INTO the pavilion (invisible from outside) and the "inside" cut removed nothing,
  so the old yellow walls stayed. List a polygon's corners anticlockwise (level x east, y north) for outward v.
- michi 2026-12-18: EVERY business name on a hand-made sign is a parody, never the real one (the first battello renders said
  "OSTERIA DEL BATTELLO" and "SAN DOMENICO"). Pass hand-written sign text through shopfronts.parody_name (Battella, Domenica).
## Albergo Gardenia, Caslano (gardenia_caslano.py, thread "Modellare l'Albergo Gardenia di Caslano", 2026-12-18)

- No open photo shows the hotel: Mapillary and Panoramax had 0 photos within 400 m of (808,-2368) and Wikimedia Commons
  only far lake views (foto_gardenia.yml, commons_photos.py -> DRAFT release foto-gardenia). The hotel's own site is
  blocked from the cloud (proxy 403): michi's rule is to look at such site photos only as a guide, in the device's
  built-in browser, never downloaded or put into textures or files.
- Company names are parodies (michi 2026-12-18): the hotel reads NAME = shopfronts.parody_name("Gardenia") = Gardenio.
- The step's frame (u along the front, v towards the road) is left-handed in world terms: an outward normal taken as
  (e[1], -e[0]) of each outline edge pointed INTO the villa and the first render showed the walls from inside (a
  see-through facade). Tell the outside by the outline's signed area (_sides). A Mesh subclass in a new frame must
  override poly_flat as well as face (see the shops note above), or the flat faces land at Da Renato.
- A palm frond on an alpha-tested atlas cell drawn on a transparent BLACK background rendered as black flecks: the
  thin leaves blend with the clear pixels when the atlas is scaled down. Give clear pixels the leaf colour.

## FLP stations of Magliaso (stazioni_flp.py, thread "Modellare le stazioni FLP di Magliaso", 2026-12-18)

- Neither stop had platforms (the tracks ran through grass and the forecourt), shelters or signs; the station was two survey
  boxes. The step builds the platforms between the OSM platform outline (outer edge) and the level's own rails (edge
  1.45 m from the axis measured on the mp_rail_head vertices, top = rail top + 0.55 / 0.35): read the track from the
  rails at build time, never from OSM alone (the OSM edges were 0.1-0.4 m off the mesh axis and the track curves).
- Wikimedia Commons: the search API answered "cirrussearch-too-busy"; list a category with list=categorymembers instead.
  The cloud cannot reach upload.wikimedia.org: the files are fetched by foto_stazioni.yml onto the DRAFT release
  foto-stazioni (with the Mapillary photos). device_bash needs a connected folder: it was no way round the proxy.
- Magliaso Paese had only 2 useless Mapillary photos: the one Commons photo (G. Gmuer 2018, CC0) is the whole reference.
- The step cut 953 wall triangles of walls_m3 under platform 2 (survey edge walls along the road): the platform's own
  side face down to the ground replaces them. Check the road side in game.
- michi 2026-12-18: every company name in the level is a parody, the railway too: FLP is "FLAP" on every sign (the same
  as stazione_ponte_tresa; place names stay real). The first renders showed the real "FLP": check every sign text
  against that rule before rendering. The Paese totem's pictures were first on its narrow ends (a box 0.84 x 0.34 m):
  put a sign's pictures on the faces as wide as the picture.
## Golf Club Lugano club house (golf_club.py, thread "Modellare la club house del Golf Club Lugano", 2026-12-18)

- No open photo shows the club house: site_photos.py (foto_golf.yml -> DRAFT release foto-golf, 137 Mapillary photos)
  found only the Via Cantonale 80+ m away behind houses, and Commons has none. golflugano.ch is blocked from the cloud
  (proxy 403); its pictures were looked at only as a guide (michi's choice) in the built-in browser on the PC. Shapes
  come from the level's own survey walls/roof heights and the orthophoto; nothing of the club's pictures is in the level.
- First renders showed the entrance lettering mirrored: an atlas quad on a wall must run left to right for a viewer
  facing -out. golf_club.Mesh.fsign now swaps the ends itself, so no caller has to know which way a wall faces.
- The rubble wall texture had a black full-height band at every tile seam: a course starting at a negative x drew its
  joint at column 0 of every course. Draw a joint only where a stone really starts (x > 0).
- Letters on a stepped (curved stair) wall placed at one height stood over the wall's top where it steps down: put each
  letter at the height of its own segment.
- michi (2026-12-18): every company name in the level is a parody, never the real one. The club's lettering and flag
  first read the real name: now "GOLF CLUB LUGANA" (shopfronts.parody_name's rule, last vowel of the longest word)
  and a made-up green shield with a golf flag. Use the parody rule for any name on a hand-modelled building.
## Raiffeisen on the Agno square (raiffeisen_agno.py, thread "Modellare la Raiffeisen di Agno", 2026-12-18)

- The Municipio di Agno (2337,682) has no open photo (Mapillary, Panoramax, Commons geosearch and Category:Agno checked):
  it hides behind cedars and a fence. michi chose to leave it as it is and model only the Raiffeisen.
- Photos from foto_agno.yml (own DRAFT release foto-agno, so parallel threads do not overwrite foto-negozi).
- The v3.2 release zips hold .cdae shapes (only ~50 .dae): render3d and step trials need the v3.1.2 zip (.dae).
- A first massing read the photo wrong (recess only in the ground floor at one corner): the bank's whole ground floor
  is set back under the upper floors, with a middle-floor block projecting at the south corner. Render the photo's
  pose (f16) before adding detail. A flat metal lid over the whole roof at coping height hid the gravel roof (white
  roof in every render): the coping is a ring strip. Random blind heights looked like a skyline: keep them uniform.
- Mapillary camera poses were off by metres: two of the seven photo poses ended inside buildings; drop such poses.
## Agno FLP station (agno_flp.py, thread "Modellare la stazione FLP di Agno", 2026-12-18)

- site_photos.py (Mapillary, 250 m) found only 16 dashcam frames of Via Lugano, none of the station: the station is seen
  from the platforms and the forecourt, where no dashcam drives. commons_photos.py (Commons categories + search, run by
  foto_agno_flp.yml into the DRAFT release foto-agno-flp) gave 15 good photos (Chris j wood, Moliva, SBB Historic).
  Try Commons first for stations and public buildings.
- dr.tint(rgb, mean) caps at 255: a colour lighter than the texture's mean (cream pilasters on a plaster of mean 200)
  comes out grey. Make the texture's mean at least as light as the lightest tone it carries (plaster now ~236).
- A noise helper with a fixed 512 size broadcast-failed on a 1024 texture: pass the size.
- Openings placed on an even grid overlapped the pilaster strips added later: put them at the bay centres.
- michi 2026-12-18: every company name is a parody, the railway too: FLP is "FLAP" (as at Ponte Tresa), agno_flp.OPERATOR.
  Four letters overflowed the 1990s name board box at the FLP font size: check the atlas cell after a name change.
- Not modelled: the FLP depot east of the tracks; the station is not an OSM shopfront place, so shopfronts.HANDMADE is
  untouched (the step cuts props/shopfronts in its box instead).
## Municipio di Neggio (neggio_municipio.py, thread "Modellare il municipio di Neggio", 2026-12-18)

- No open photo of the facade exists: Mapillary had 16 images in the bbox but none within 300 m and looking at the site
  (also with SITE_ALL=1, the env switch added to site_photos.py that keeps photos regardless of view direction),
  Panoramax none, KartaView 0 (its old host api.openstreetcam.org fails SSL: use api.kartaview.org), Wikimedia only the
  flag and the coat of arms (public domain, in dati/). The Commons API answered non-JSON on the first run (no UA): send
  a descriptive User-Agent and print the status before json(). The model is from the SWISSIMAGE ortho + LiDAR heights;
  the facade design is a Ticino town-hall guess until michi sends photos.
- The site frame here is RIGHT-handed (N = T turned +90 deg), unlike negozi_magliaso's: the RIGHT vectors per facing
  differ; check text from both sides in the renders. da_renato.Mesh has no wall(): the subclass adds it.
- house_details shapes have their position at the tile corner (e.g. -6400,-256): a cut by "shapes within R of the site"
  misses them; cut by triangle centroid on every shape of the group.
- Downpipes dropped straight from the gutter 0.6 m off the wall read as free poles in the renders: run them along the
  wall with an elbow out to the gutter.
## Novaggio centre by hand (novaggio_centro.py, thread "Modellare il centro di Novaggio", 2026-12-18)

- The v3.2 release and opt_B zips hold only .cdae (no .dae): a finishing step and render3d need the Collada, so work
  on opt_A (magliaso_pura_opt_A.zip of the optimization-test pre-release) and ship .cdae only for an in-game overlay on B.
- site_photos.py reprojects every panorama towards ONE centre point: a run for four buildings aimed them all at the
  municipio. Run it once per building (foto_novaggio.yml reads "x y r name" lines from the stamp file).
- Whole village blocks are ONE swissBUILDINGS3D object, and a facade's plaster triangles span several real houses:
  cutting by triangle centroid in a site polygon left half-faces (triangles) of the old colour and windowless
  fragments. novaggio_centro.plaster_of clips each vertical triangle to the sites along its foot line and draws the
  rest again in its old vertex colour. Clipped pieces come out of the triangulation with any winding: wind each
  one to the face's normal (_facing), or half the wall faces turn inside out (a probe read the south facade as north).
- shapely.ops.triangulate is a Delaunay of the points, not of the outline: a concave wall (arcade) lost faces;
  use shapely.constrained_delaunay_triangles (shapely >= 2.1). A front.difference(arches) whose arches rise over the
  wall top is a MultiPolygon of pillars: size the arches (more, narrower) so their crowns stay under the cornice.
- Grouping wall faces by rounded (angle, offset) keys split one wall at every bucket edge: join them by single link.
- "Blind if another building is in front" must compare heights: a garage terrace in front of the hotel blanked the
  whole facade above it. Columns that hit a neighbour's eaves move a little, the same on every floor.
- Every business name is a parody (michi 2026-12-18, also hotels and restaurants): Pizzeria della Posto, Belcantoni.
- Renders at a Mapillary panorama's pose: site_photos crops at hfov 100, pitch 8, 1600x1000: three.js fov is the
  vertical one, 73.4 deg at that aspect.
## Ospedale Malcantonese at Castelrotto (ospedale_malcantonese.py, thread "Modellare l'Ospedale Malcantonese", 2026-12-18)

- No open photos of it: site_photos found 0 Mapillary/Panoramax images within 220 m (foto-strada none within 400 m), and a
  Commons search (commons_photos.py, foto_ospedale.yml) returned only milestones, maps and old aerials. michi chose to use the
  hospital's own site photos by eye only (never downloaded or committed). The site is www.oscam.ch/ospedalemalcantonese
  (Fondazione Giuseppe Rossi, not EOC); ospedalemalcantonese.ch does not load.
- The released v3.2 is variant B (.cdae): render3d failed with UnicodeDecodeError on its shapes. Render from the opt_A zip
  (pre-release optimization-test, Collada).
- The hand-drawn outline runs along the facades, so half of the facade triangles' centroids lay just outside it and the
  first run left the whole car-park facade pink with shutters: pad the cut polygon (HOSP_PAD 0.8 m).
- Telling the 1928 villa by "sloped roofs" took every sloped survey roof of the complex (730 m2 instead of 350) and gave the
  villa texture to a modern wing: the villa is a hand polygon round its orange roof, sloped roofs inside it only.
- The sign text at 150 px ran off both ends of its atlas cell ("SPEDALE MALCANTONES"): fit the font to the cell.
- The south facade of the stepped wing is 3-5 m pieces: a 6 m minimum gave balconies to 5 places only (now 3 m: 107).
- michi 2026-12-18: every company or institution name on a hand-modelled building is a parody, never the real one (the
  first renders said "OSPEDALE MALCANTONESE"): use shopfronts.parody_name -> "OSPEDALE MALCANTONESI".
## Municipio and Crai of Breno (breno.py, thread "Modellare il municipio di Breno", 2026-12-18)

- breno.Frame first put v to the LEFT of u (out of the front) while the RIGHT table copied from negozi_magliaso is written
  for a frame with v to the RIGHT of u: the Crai came out on the wrong side of its wall line (built over the car park,
  the old building left standing) and every picture of a left frame would read mirrored. Frame(..., right=True) and
  Mesh.picture flips RIGHT by the frame's hand. Draw the new mesh's vertices over the old ones on a top view
  (old shapes red, new blue) after the first run: the side renders did not show it at once.
- A planar solar panel quad taken from the orthophoto outline sank into a hipped roof (only a strip along the ridge
  showed): keep it inside one slope's plane (between the hips, beyond the ridge).
- Survey/OSM ids skipped by shopfronts.HANDMADE: w366205255 (Crai), n310017133 (shop node), w366205183 (municipio).
  The step also cuts edifici_veri's veri_e09 (the Crai) and drops the emptied shape. Sign: parody "KRAI" (michi
  2026-12-18: every company name a parody; the municipio's "CASA COMUNALE" stays).
## Wayside cross at Bedigliora (croce_bedigliora.py, thread "Mettere una croce all'incrocio sotto la scuola media", 2026-12-18)

- Mapillary and Panoramax have NO photo within 140 m of the junction below the scuola media (site_photos, foto-croce):
  only the orthophoto. The GWR names the school (gbez "SCUOLA MEDIA BEDIGLIORA", -1684,1539); OSM has no maxspeed there,
  so the zone 30 start was read from the paint on the ortho.
- A step that reads the road faces of a .cdae level (variant B, the releases since v3.2) finds them wound the other way:
  "up" by n_z > 0 found none; take |n_z|. optimize_level.parse returns the triangle indices as one row per corner
  ([vertex, normal, uv, colour]): take column 0, a plain reshape(-1, 3) mixes the inputs.

## Joining the hand-made houses into one test (thread "Unire tutte le case a mano in una prova", 2026-12-18)

- 22 thread branches (one per building) each added a line after negozi_magliaso in build_level.FINISH and a set into
  shopfronts.HANDMADE: merged one by one on optimization with `git merge-file --union` for those files and CLAUDE.md.
  The union of HANDMADE is NOT valid Python (every branch closes the set with `}` on its own last line): rewrite the
  set by hand and check every branch's ids are still in it.
- The photo workflows foto_*.yml have `push: paths:` on a stamp and NO branch filter: a branch that brings them all in
  could start 22 photo downloads at its first push. They are left out of the integration branch (the photos are on the
  draft releases already); site_photos.py / commons_photos.py differ in every branch and keep one version there.
- One overlay for all the steps: case_mano_overlay.yml (the distributori_overlay.yml recipe: v3.1.2 + v3.2 steps + the
  house steps in FINISH order, compile, files that differ from the v3.2 zips). All steps run on one level, so its
  props/items.level.json holds every group: never stack the per-thread overlays, the last one's items file wins.
- da_renato.Atlas(2048) does not check the bottom: adding the hotel/municipio signs pushed the parasol cells to
  negative v (the blue parasol came out orange). Check min(v0) of every cell after adding to an atlas.
- A wall sign placed at the plane's lowest foot (z0) sat on the ground where the foot runs down a slope: take the
  ground under the sign. With no open photos (Hotel Novaggio, municipio) the outlines come from the survey blocks.
- Joint in-game test (2026-12-18, the main PC, nightly v3.2 + zz_mng_case_mano, load 2 min 14 s, no NO-MATERIAL):
  21 of 22 groups loaded. The cross of Bedigliora was missing: its TSStatic had "name": "croce_bedigliora", the name
  of its own SimGroup, and the game drops an object whose name another object already has ("identical name ...
  expected classname TSStatic"). Never name a TSStatic like its group. Look-alike marks still read as the real ones
  in the game: two yellow humps (= the arches), a white X on red (the bank), a lone orange M: now three round hills,
  one gable over a bar, "Mg". A name check on the atlas PNGs alone missed them: check the logos too.
- In PowerShell, gh --jq filters with double quotes break: parse the JSON with ConvertFrom-Json instead.
- The "stone roof crossing a slate roof" south of the Ponte Tresa FLP station (-655,-2483, joint test) was no geometry
  fault and is in v3.2 too: one T-shaped grey stone roof in the orthophoto, whose survey parts got two roof kinds
  (bld_roof_metal and bld_roof_piode), so the two textures met along the hips and read as two roofs through each other.
  lungolago_step now moves its metal faces to piode (retag_dae, every geometry that has both lists). Read the roof
  materials and the orthophoto before calling crossed roofs a geometry bug.
- The cloud cannot write to a Remote Control session another turn started (send_message is refused): stop it and start
  a new one with the instructions. Shots reach the cloud when the RC session commits small JPGs to the branch
  (beamng/verifica/case_mano/shots).
- Second joint test (2026-12-18 17:30 local, same kit, new overlay): load 2 min 17 s, no Failed to load / NO-MATERIAL /
  Lua / "identical name", all 22 groups loaded (the cross has its TSStatic). The small dark block in the sky over the
  Migrus (caslano_flp_strada1) is still there and only seen from the road: no piece of caslano_flp floats (connected
  components of both shapes checked); most likely a lamp head behind the shop with its pole hidden by the shop. Views
  from the AI-road nodes (mngcase.lua) sometimes face a wall or stand in grass: pick the node by the free line of sight.
- The nightly with the houses was made by merging the tested overlay into the current nightly map zip
  (nightly_case_mano.yml), not by rerunning nightly_v32.yml: that one starts again from v3.1.2 and would have dropped
  the ai_graph patch that thread put on the nightly zip. Check what a nightly zip already carries before rebuilding it.
## Second round of hand-made buildings, Caslano (caslano_giro2.py, thread "Modellare altre case a mano", 2026-12-19)

- A new branch made from claude/project-thread-xoq4m1 fires foto_negozi.yml, foto_ponte.yml and foto_strada.yml at its
  first push (they only ignore xoq4m1): add the new branch to their branches-ignore before the first push.
  foto_giro2.yml takes "NAME X Y R" lines from beamng/verifica/giro2/foto_stamp.txt -> DRAFT release foto-giro2.
- The OSM "Piccadilly" station at Caslano (96,-1977) is Eni in the 2016 photos; its current look is unknown: it uses
  fuel_stations' "Piccadolly" look-alike. The old fuel_stations station there (fuel_2803837402: shapes, POI, areas,
  facility, zone) is dropped whole by the step.
- The Denner pylon placed in the Denner block's frame stood on the road edge and faced across the road: give a sign
  that stands by a road its own frame along that road.
- dm.Mesh writes nothing for an empty decor mesh: bng.write_dae fails on an empty builder (np.concatenate of nothing);
  skip meshes with no triangles.
- Scuola media (no open photo at all): massing from the survey roofs, look from the canton's brochure (brick on the two
  main facades of each volume, precast window surrounds, render elsewhere; brick colour unpublished, a guess). Faces
  built in several directions with one helper came out inside-out on some walls: wind each quad to its normal (oface).

## Agno old square, Casa Paladina, Caslano primary school (scuole_paladina_agno.py, round 2 group 2, 2026-12-19)

- The step reuses pura_cantonale's engine (pura_cantonale_step got spec_path/group/name/prefix/house_cls/pictures;
  defaults keep Pura byte-identical). Three pitfalls of the first runs: (1) one shape for all houses of a spec put
  its origin at the centroid of Agno + Pura + Caslano, in the fields 1 km from any of them: render3d culled it and
  the "after" showed the houses WITHOUT walls (the old ones cut, the new ones not drawn). One shape per site now
  (SITES); the engine appends to the group's items.level.json when it exists. (2) The final zip loop
  `for name, data in new_files` shadowed the step's `name` argument (KeyError in the last print). (3) An awning
  cell is only made for items of type "awning": a new item that draws one must be listed in textures().
- Old shopfront signs ("Bar Soldate" boxes) stand ~0.5 m in front of the wall: a region drawn on the wall line keeps
  them. Draw the street side of a region 1.5 m out (on a build HANDMADE skips them anyway).
- A house's walls came out concrete grey: its walls included bld_plinth triangles, which take the plinth colour
  (concrete) unless the spec says "plinth": {"plaster": true}. Count the wall materials in a region before guessing.
- Facade lines read off the orthophoto were 1-2 m off and 5 m too long at Paladina (windows hung in the air past
  the corner): take facade lines from the wall planes (work/segs.py style clustering), never from the ortho.
- The school's field side is a 2-storey podium wall (284.9-293.3) with a set-back storey above (to 296.8): windows
  counted up from the ground put the upper row behind the podium. "auto" with "from_top" lays the rows down from
  each plane's top. Paladina and the school have no open street photo: the look is a guess from the ortho.
- The bocce court of Paladina was not built: the terrain drops 5 m along its 17 m (the real one is on a terrace).
- michi's review ("fixxa il tetto"): top-row windows and shutters stood right under or over the eaves (Farmacia corner,
  Paladina where the house steps down to a lower roof), and the Centrali's wall above the Soldate roof was painted the
  Soldate's pink (a region edge drawn on the shared wall line hands the taller neighbour's upper wall to the lower house:
  draw it 0.5 m into the lower one). Auto windows keep EAVE_CLEAR 1.0 m under the wall top and spec windows are
  checked against the wall triangles (House.under_eaves, 0.7 m) and dropped where they would hang over a roof.
  Run the step with report as a PATH (build_level turns True into one): report=True crashed on .replace.
- michi's photo of the Agno junction (2026-12-19, from the lane beside the Caffè, heading ~10 deg): the foto-giro2
  ortho crop (agno_piazza/ortho.json) lines up with the level to the metre here, unlike Caslano's. The step now also
  dresses the brick block across the junction (brick infill i_brick, travertine ground floor, DYNAMEC LOOK), the
  salmon house on the Bioggio road (the east part of the same survey block: its roof steps down 4 m at x 2353), the
  pink/cream/yellow row with the grey blind gable, the garden front (pillars, railing, flags, Bioggio/Lugano sign,
  hedges, bollards) and the lane paint (x_line/x_teeth/x_arrow on the road tops, mp_road_paint). The rules' dashed
  centre line ran up the two lanes there: unpaint() removes markings_net triangles under UNPAINT polygons first
  (532). The photo's houses were found by bearing from the pose, not by guessing from the render.

## Second round, group 3: Bioggio strip, Kurhaus Cademario + Hotel Cacciatori, municipio of Aranno (2026-12-19)

- Steps aranno.py, cademario.py, bioggio.py on a shared kit (case_kit.py: breno's Frame/Mesh + flat roofs of any
  outline, curtain walls, ribbon windows, solar rows, letters, one run_step that cuts the old pieces and writes the
  solid + decor shapes). run_step takes `mats=` for a group's extra materials (bioggio's cassette cladding).
- The v3.3 release zips hold .cdae only: develop and render a hand-made step on the extracted v3.1.2 zip (.dae).
- The SWISSIMAGE crops of foto-giro2 lean tall buildings' roofs metres off their footprint: take positions from the
  level's swissBUILDINGS3D meshes (a 0.5 m height probe of the shapes), not from the ortho.
- The probe's min-area rectangle is not the building: the Aldi block is an L (a notch in the south-west) and its
  rectangle's corner stood 4 m off the real one. Draw the probed height map and read the corners off it.
- The Bioggio Migros of the level is the old complex: the GWR has the new 4-storey block of 2025 (egid 191798600).
  Check the GWR's build year against the level's shapes before copying the old outline.
- Fuel stations the level does not know as amenity=fuel (SOCAR Bioggio) have no props/fuel objects: their old
  canopy is a survey building, cut with the buildings group.
- cademario.py: the old shapes reached 4-6 m beyond the probed walls (balconies, roof eaves of the survey): the first
  cut outline left tan wall pieces in front of the new balconies. Pad the cut outline to the old eaves.
- aranno.py: a balcony slab over the portal hid the MUNICIPIO letters from the street: check a sign from eye height.
- Mapillary at Bioggio sees the strip only from the roundabouts (50-150 m): the facades are a reconstruction.

## Curio and Bedigliora by hand (curio_bedigliora.py, thread "Modellare Curio e scuola media di Bedigliora", 2026-12-19)

- One step for four places (Municipio of Curio, Osteria Righini -> RIGHONI, the Garage Bivio fuel station -> BIVO,
  the Scuola media of Bedigliora) with a generic frame class (Frame/FMesh/Bld: walls, bands, pilasters, windows with
  shutters and grilles, hip/gable/flat roofs) instead of one module per building.
- da_renato.Atlas(2048) overflowed AGAIN (y of the last cells negative): the shop windows showed CASA COMUNALE and the
  school ribbons the town plate. Atlas(4096) and an assert on min(v0) >= 0 in textures().
- The fuel station's ground first came from the roof raster's lowest wall foot (568.6): the forecourt is the yard
  faces at 574.4-574.5, 6 m higher (the garage stands into the slope). Read the ground from the paved faces
  (roads/surfaces, yard_wear) beside a building, not from its walls.
- The Bedigliora long block stands in two levels of ground: the west front's south half at 586.3, its north half in the
  court at 589.2 (the upper floor's level): the entrance is on the court; no lower window row there.
- render3d cameras placed from map guesses on the Curio roads ended inside the stone walls along the roads 3 of 6 times:
  take the camera's xy from road_wear/road_m3 vertices (scr surfz.py) and z = road + 1.5 m.
- No open photo of the Bedigliora school (Mapillary/Panoramax 0): modelled from the orthophoto and the survey's roof heights.

## Magliasina bridge to the road up to Pura from michi's moto photos (magliasina_caslano.py, thread "Modellare il tratto Magliasina-Caslano dalle foto", 2026-12-19)

- Photos 1-3 of michi's 12 moto screenshots (ride Magliaso - Beride): the Cantonale deck NE end (guard rails, delineators,
  granite bollard, 50/Caslano sign post), the junction with the pastry shop (parody SOLARO), pink house, rustico with the
  asbestos board, and the builder's fence (parody EVC) + bus stop on the road to Pura. One step on case_kit.py (copied
  from the round-2 G3 branch puj1yz: merging both branches gives the same file twice, keep one).
- case_kit.run_step reads ZLO/ZHI in the cut rule BEFORE build(): setting them inside build() failed with
  AttributeError. Give them as class attributes. A "street" item group with no cut uses ZLO > ZHI.
- breno.Ground is the terrain only: on the decks and the junction the props need the road tops. magliasina_caslano.Tops
  rasterises the up faces of roads/ and props/ponte_magliaso (0.25 m) and falls back to the terrain.
- A camera at the photo's apparent spot can stand on the pavement before the crossing: photo 3 was taken past it, in the
  lane (pose from the Pura road axis, s 12 m, 1.6 m to the right). The level's round forest bushes stood on the fence
  line at 5.3 m from the axis and hid it: the fence is at 4.5 m (on the verge, as in the photo).
- No in-game test yet; not in any overlay/nightly STEPS.

## Osteria, hairpin banners, yellow house from michi's motorbike photos 4-6 (colomba_tornanti.py, 2026-12-19)

- The three photos had no place names: the dashboard clock (17:22 on all three) put them within ~1 km of each other on
  the Cantonale Magliaso -> Pura (strada_cantonale_i1_0, s 64 / 203 / 392). First guesses from the look alone (Pura
  core, the strada_cantonale_1 hairpins, i3_0/i4_0, downhill views) were all wrong: read clocks, speedos and signs in a
  rider's photo before searching the map.
- "Osteria Colombo" is in no OSM tag (no shopfronts.HANDMADE id); local.ch, restaurantguru, wanderlog are blocked from the
  cloud (403). Parodies: OSTERIA OC COLOMBA, Swizz scaffold boards, SO.GA.COS tarp, MONTE LEMMA.
- The first photo-4 render at s 48 was 50 m from the houses: compute the camera's distance to the target along the AI
  road before rendering, a wide action-cam photo looks further than it is. In the level the house in scaffolding was
  red; the red house of the photo is the one behind the osteria.
- The hairpin's guard-rail box also takes the INNER rail (633,-944): pick the outer rail by distance from the hairpin
  centre (> 11 m) before laying banners along it.
- Decor-only parts (railing, hedge, banners, sign) are classes with a tiny outline and ZLO = ZHI = 0, so run_step cuts nothing.
## Lamps and poles on the carriageway (props_off_road.py, 2026-12-19)

- michi's screenshot "poco prima di Pura c'è un palo in mezzo": the lamp at (287.2, -892.3) stood inside the right edge
  line of the Cantonale (the same lamp the AI traffic hit in the 2026-12-18 tests). The panorama-measured lamps
  (dati/lamps.json) keep the foot the photos gave and lamps.py never tested them against the carriageway mesh, which on
  the Cantonale is wider than the old survey line: on v3.1.2 27 lamps/poles stood within 0.35 m of mp_road_* faces at
  their own height, plus one hydrant with its foot on the asphalt.
- A first pass that tested every game model with the 0.35 m ring flagged 71 and dropped 16 hydrants/bins/benches:
  those stand 0.35-0.4 m beyond the edge on purpose (see Props). Poles (light|lamp|pole|sign|post) take the ring, the
  rest only the foot.
- Finish step props_off_road (after radars, before ai_graph/forest_props, needs Collada roads): moves a pole out across
  the nearest AI road to edge + 0.6 m, else to the other side of the road turned half round (light moved with the arm),
  else drops it with its SpotLight. v3.1.2: 14 moved (3 to the other side), 14 dropped (narrow Cantonale between walls).
  Idempotent (second run: 0 on the road). (459, -964), hit in the AI test, is not on the mesh: not touched.

## Climb through the wood, Magliaso -> Pura (salita_bosco.py, thread "Modellare la salita nel bosco dalle foto", 2026-12-19)

- michi's motorbike photos 7-9: the orange house over the Cantonale (level building at 549,-979 / 561,-985), the
  "Residenza ai Ronchetti" wall at the Via Pianca junction (460-505,-963..-979) with its log fence and the wire net
  over the north guard rail, and the fern bank in the wood (x 285-445). Parody on the plaque: RONCHITTI.
- case_kit.run_step crashed (IndexError) on a piece with an empty outline (shapely.Polygon()): give pieces that cut
  nothing (stairs, fences, ferns) a tiny box outline with ZLO = ZHI = 0.
- The kit's mp_kit_concrete has strong dark streaks: on a 30 m wall it read as a black slab. A vertex colour is a
  multiplier of the texture: 150 on a texture of mean 150 came out near black; use ~230 and a softer texture.
- render3d views of this climb showed big grey slabs over the road (the coarse far terrain): lower it ~30 m in the
  scratch renderer (Renderer._terrain monkeypatch) before reading anything from a view.
- Ferns: a first pass (1 m grid, rise < 1.6 m + 0.9 per m, slope < 50 deg) gave 1,134 clumps, mostly far up the bank;
  0.6 m grid, rise < 2.2 + 1.3 per m and slope < 62 deg: 2,733 clumps right to the road edge (+218k decor triangles).
- michi's review: the concrete stairs by the orange house were not wanted (removed), and the Ronchetti wall face is
  dark rock, not the streaky "concrete" that read as wood planks. Vertical streak textures read as wood.

## Way into Pura and the San Martino square (pura_arrivo.py, thread "Modellare l'arrivo in paese e la piazza dalle foto", 2026-12-19)

- michi's motorbike photos 10-12 were all in PURA, not Biogno (michi first thought the square was Biogno; Biogno's
  "square" is a small court with a fountain and no church): 10 = the climb to the Piazzale Latéria, 11 = the painted
  PRESTINO house, 12 = the square under San Martino. Find a photo by its road geometry and landmarks (dome, church
  terrace, wall ends) on a top render, not by a place name.
- pura_cantonale (2026-12-18) had put Osteria Milo's signs on the PRESTINO house (h28s) and taken Prestino for gone:
  the Mapillary positions of Pura are 8-15 m off to the south of the truth. The spec now has Prestino on h28s and
  Osteria MILA on h28m, checked against the house lengths and two 2019 photos.
- render cameras with z from the terrain (breno.Ground) stood under the road mesh where the road is built over the
  terrain (grey foreground): give cameras on roads an explicit z, or read it from the road faces.
- The first p10 camera at the Mapillary pose stood on the forecourt 5 m off the Cantonale: the guard rail looked
  wrong from there. Put the camera in the lane the photo was taken from (right lane, 1.5 m off the AI line).
- Pink edge bands laid at a fixed offset from the AI line ran down the middle of the open junction south of
  Prestino (the level's carriageway is wider than the real one there): bands follow the edge of the carriageway
  faces (edge(), smoothed) and only where the photo shows a kerb.
- The rock bed of photo 12 lies where the upper lane's retaining wall meets the Cantonale: its corners against the
  wall read the upper lane's height (1.5 m higher) and the bed stood as a tilted slab. Heights are read on the main
  road's faces east of the wall (MAIN_X) and the kerb runs down to the lowest surface. The bed stands inside the AI
  road's width of strada_cantonale_i3_0 (as the real one does): watch it in the next traffic test.
- Not idempotent (refuses a level that has the shape). Not in any overlay/nightly STEPS yet; not tested in game.

## Via Golf underpass by hand (via_golf.py, thread "Sistemare il ponte con i muri rotti", 2026-12-19)

- michi's v3.3 screenshot of "the bridge" was the Via Golf underpass under the FLP (874,-1306), found by scanning for
  asphalt over asphalt, not by the AI roads (an AI-road crossing scan found only the Bioggio overpass). No Mapillary or
  Panoramax photo there (foto_viagolf.yml -> DRAFT release foto-viagolf holds the ortho crop only).
- Cause: walls.wall_geometry takes a survey wall's top from the LiDAR crest, which over a deck IS the deck: within 3-5 m
  of the decks all four walls of the cutting (two outer, two between road and footways) climbed 1.5-2.5 m to the deck,
  the inner ones as slanted slabs across the view. The footpath deck beside the rails also had a road-bridge skirt
  (mp_road_wall) and a 5 m untextured parapet. Any survey wall under or next to a deck can do this.
- Finish step via_golf (after croce_bedigliora, data dati/via_golf.json): cuts every walls_* triangle in the cutting and
  the footpath deck's skirt/parapet, builds concrete abutments + wing walls (top ramps from the old wall tops at the zone
  ends to the coping), the inner walls again at the height they have where they leave the zone, and one slab with an
  edge beam and a galvanised railing. Not idempotent (refuses a level that has the shape).
- First run: the inner walls became pillars up to the deck: the footway heights were read with ponte_magliaso.Tops,
  which keeps the HIGHEST top, and the footpath deck (mp_path_paved, 295.3 m) lies over the footways (291.6 m). Read
  heights under a deck from faces filtered by height.
- The v3.3 .cdae tiles of the area (walls_m3_+02_-04, road_m3_+02_-04, rail_+01_-03, sidewalks_+01_-03) have the same
  per-material triangle counts as the v3.1.2 DAEs: an overlay built from the v3.1.2 DAEs of those tiles fits v3.3.

## Nightly v3.4 (thread "Unire i lavori di stasera nella nightly", 2026-12-19)

- 14 branches of the 2026-12-19 threads merged on claude/project-thread-y4i5hd (from xoq4m1 = v3.3). Every conflict was
  "both sides add lines" (FINISH rows after croce_bedigliora, CLAUDE.md sections, the foto_* branches-ignore lists,
  shopfronts.HANDMADE): a scripted union of both sides (ours + theirs) solved them, BUT on shopfronts.HANDMADE it left
  three closing braces `}` in the middle of the set (each branch closed the set after its own ids): a syntax error the
  merge did not show. After a union resolve, compile every touched .py and count the set's entries.
- case_kit.py came in five branches as the same file: git merged it without conflicts.
- The v3.3 zips are .cdae only, and the shape steps need Collada: nightly_v34.yml starts again from the v3.1.2 zip and
  runs the whole chain (nightly_v32 steps, the 18.12 houses, the 19.12 steps in FINISH order, ai_graph again, tufts,
  edge_blend), then compile_shapes and roofs_two_sided. The whole chain (51 steps) took 34 min on the runner, compile
  3.5 min, packing 11 min: a full rerun is cheaper than an overlay on the v3.3 zip and keeps ai_graph in step with the
  new houses. The stamp's first word "publish" uploads to the nightly; anything else is a dry run (reports on the draft
  release nightly-v34-test). Dry run 50548347858: map zip 1.50 GB, skin 1.05 GB.
- terrain_spikes (eq3a1l) came in after the dry run and goes right after season in the chain: on the runner it took
  15 min on the .dae level (its thread measured 10.5 locally), the whole Steps A 65 min. Publish run 50553519247
  (2026-12-20 00:50Z): spikes over 0.5 m 5,382 -> 660, all 10 roundabouts filled.
- ai_graph run again on the new level gives the same graph as v3.3 (34 pieces, 647 dead ends), but spawn_pura is now
  reported left in a lane (v3.3 had moved it off): cause not looked at (pura_arrivo's square is a guess).

## Nightly v3.4 in game: NO TEXTURE walls, no visible blend, drawn plants (thread "Correggere i difetti della nightly v3.4", 2026-12-20)

- michi's rule (2026-12-20, for good): use BeamNG's own assets wherever the game has one ("usa pf vegetali di BeamNG, non
  costruirli da 0"); never draw plants (hedges, shrubs, trees, palms, ferns) or common objects from scratch. List the
  game's level zips (`unzip -l content/levels/*.zip | grep -i <name>`) before modelling anything.
- Every wall of the v3.4 nightly was black with the game's "NO TEXTURE" pattern (michi's screenshot, hairpins above
  Magliaso). First guess, texture cooking still running after the load, was WRONG (michi: "c'è scritto no texture"). All
  files of the materials existed and beamng.log had no error; the only thing new since the in-game-tested walls was our
  own detail map t_wall_macro_d.data.png (wall_textures v3, 2048 px RGB). Every other detailMap of the level points at a
  game file and renders. wall_textures now uses Italy's /levels/italy/art/shapes/buildings/t_macro_concrete_detail.data.png
  (no detailBaseColorMapStrength) and no longer writes its own. Why the game refused ours is not known (not tested
  in game yet; an override zip zz_mng_muri_prova.zip with only the two materials.json went to michi). Before shipping a
  new texture kind (detail, macro, normal), test one material with it in game first.
- edge_blend v1 (3 m band, per-vertex dither) was in the nightly .ter (749,513 vertices changed) but invisible in game:
  "non hai sfumato niente". The game blends a layer over one 1.5 m square, so a dithered 3 m band is only a ragged line,
  and each layer's own base colour map (forest 256 m tile, meadow whole map) still switched at the line, which is what
  the eye sees from more than ~30 m (base colour, not detail). v2: band 7 m (+-30 %), coarser dither (FINE_M 1.2), and
  ALL forest/meadow layers share one whole-map base colour map (t_base_natural_b.png, 1024 px) mixed from the layers'
  own maps by the blurred (14 m) share of each layer: the base colour now fades across the edge whatever the layer.
  Italy does the same (one t_terrain_base_b for every layer). Every base map of a TerrainBlock must be baseTexSize
  (1024) px.
- Hand-made sites drew plants as meshes: case_kit's blobs on tubes (trees, shrubs), green boxes (clipped hedges: the
  "steps" along the Osteria Colomba railing), salita_bosco's 2,733 flat fern clumps (218k triangles, bluish fronds over
  the gravel). Finish step vanilla_plants (after pura_arrivo, before vanilla_palms) removes every *_leaf / *_fern
  triangle of the sites (not trees/, vineyards/, battello's potted palms) and the trunks under the crowns, and places
  forest items: Italy's cypress_hedge_3m along box runs, generibush_small / fluffy_bush for shrubs, fanpalm_short /
  cypress_tree / ECA tree_oak_sml_a/b for crowns on trunks (on the trunk's foot, not the terrain: terraces), ECA
  lush_ferns_* (one per 1.4 m cell). Clustering leaf triangles in 0.35 m voxels of their CORNERS split one blob crown
  into ~40 "trees" (blob triangles are bigger than a voxel): link triangles whose corners are within 0.45 m (KD-tree
  pairs). A hedge run's segments follow the run (binned centroids), not the PCA line. On the 4 sites of 2026-12-19
  (v3.1.2 + those steps): 105 plants + 913 fern clumps, 227k triangles removed, 2 s.
- The EVC fence panels on the road to Pura (magliasina_caslano, photo 3) were "tutti storti": the fence line was the
  raw road axis offset by 4.5 m, which folds back inside the bend (a 0.8 m panel turned 26 deg, neighbours 20 deg
  apart), the first panel from the junction corner was ONE 10 m stretched picture, and each panel stood on the lower
  ground of its two posts (steps). Now the axis is smoothed over 12 m before the offset, the corner run is cut in
  3.5 m panels, and the feet follow the ground smoothed along the posts (fence_z).
- The cloud container has to rebuild a site's DAEs to test a step on them (the nightly ships .cdae): the released
  v3.1.2 zip + the site steps alone (colomba_tornanti, salita_bosco, magliasina_caslano, pura_arrivo: 30-40 s each)
  on a cp -al copy was enough.
## All the other petrol stations by hand (benzinai.py, thread "Modellare a mano tutti i benzinai", 2026-12-20)

- Eight stations were already hand-made in other steps; the rest (OSM amenity=fuel in area.polygon + the two Caslano
  ones OSM tags only as their shop: SOCAR Via Colombera / "Mio", IP Euro Service Via Cantonale 36) still had the
  survey's bare canopy slab on roof_posts' posts. The generic fuel_stations step only ever built one station (the
  Caslano Piccadilly, later replaced). The boat pump on the jetty south of Caslano (n3036859522) is left out.
- Pumps, islands, payment terminals and extinguishers are Italy's petrol station kit (italy_petrolstation_*.DAE,
  TSStatic "Collision Mesh" as Italy's prefabs): pumps 0.2 m up on concrete_base, their x along the island, faces
  +-y (pump_a 0.46 m, pump_b 0.33, pump_c 0.23 from the axis). Only the branded parts (fascia, totems, shop boards)
  are drawn. Cut-out letters need an opacityMap (the step writes t_benzinai_atlas_o.data.png itself).
- The step also adds the refuel points of Coop Pronto, SOKAR Bioggio and BIVO Curio, which had pumps but none.
- Overpass from michi's PC browser failed (overpass-api.de no load; kumi.systems and private.coffee "runtime error
  open64 osm3s_osm_base"): the repo's OSM extract was enough. The Italy kit is not in the cloud: its DAEs came off the
  PC (italy.zip) through the folder tools and need their own reader (node transforms with big scales,
  render3d._read_dae_parts finds nothing in them); for renders they become vertex-coloured preview DAEs in a
  render-only copy (scratch preview_kit.py). The nightly v3.4 zips are .cdae: develop on opt_A (Collada).
- dm.Cells.pack(2048) was full with five totems + letters: 4096. A.cells holds uv fractions, not pixels: keep the
  picture aspect apart (A.aspect) for letter sizes.

## Ponte Tresa customs by hand (dogana_ponte_tresa.py, 2026-12-20)

- The lakefront thread (lungolago_ponte_tresa) stops at the houses of the customs square: the customs itself (canopy
  over the bridge end + office on the lake, survey record in bld_m3_-02_-07) was still the survey block with
  buildings_mesh's passage cut through it. Read a neighbouring step's list of facades before assuming a site is done.
- The first foto_dogana.yml run failed on the Commons part: the Wikimedia API answered non-JSON to the User-Agent of
  site_photos (a bot UA without a version). "MagliasinaNGPhotos/1.0 (<repo url>)" works from the runners; the Commons
  part is now non-fatal. Commons geosearch (namespace 6, 400 m) gave the aerial "Brücke mit Zollstation" and the view
  from the river that Mapillary lacks. With SITE_PANO_ALL the index's "file" of a panorama is a template
  ("_b{bearing:03d}"): list the jpgs on disk for contact sheets.
- The nightly v3.4 zips are .cdae (render3d dies with UnicodeDecodeError): render and trial a hand-made step on the
  v3.1.2 zip (.dae) + the neighbouring steps of the site (here lungolago_ponte_tresa, 28 s) on a cp -al copy.
- Columns placed on the survey "pavement" polygon still stood 0.8 m in the asphalt where the road's corner curves out
  beyond it (u 24 at the canopy's NE end): check posts against the road asphalt faces in the road's own frame
  (union of mp_road_* triangles in u, v), not only against the AI line.
- The booth stands on the island between the lanes in the photos; the level's AI road there is one two-way road, so
  the booth went on the NW pavement under the canopy instead.

## Shops of the western villages by hand (negozi_ovest.py, thread "Modellare a mano i negozi dei villaggi a ovest", 2026-12-20)

- Seven OSM shops in six places: Sessa alimentari + post agency (veneer front over the old house, parody LA PASTA),
  Cas'Arte (CAS'ARTO), Alimentari ul Buthegin (UL BUTHEGUN), the Cambrosio farm shop (CAMBROSO), Café do Suiso
  (CAFÉ DO SUISU) and the Bedigliora pharmacy (FARMACIA BEDIGLIA). Photos: foto_negozi_ovest.yml -> DRAFT release
  foto-negozi-ovest. Sessa, Cas'Arte and Buthegin have no street photo (ortho + survey only); the Café's photos are
  100 m away; only the pharmacy and Cambrosio have usable ones. The step reuses curio_bedigliora's Frame/FMesh/Bld
  (their methods name mp_cb_* materials: renamed to mp_no_* when writing).
- A cut-out material (alphaTest) on a shared atlas drew its letters as a solid dark board in render3d (and would in
  the game): the colour map's alpha is ignored, BeamNG 1.5 takes the opacityMap only (see the palms note). The step
  writes t_no_atlas_o.data.png and names it in mp_no_cutout. Give clear pixels the letters' colour (no dark fringe).
- Sign text at a fixed font size ran off its atlas cell again (FARMACIA BEDIGLIA, CAFÉ DO SUISU): negozi_ovest._fit
  sizes the font to the cell. Look at the atlas PNG after every sign change.
- Cas'Arte: the survey has an open shed on posts (gable wall, piode roof, roof_posts' posts) across the lane in front
  of the house; the 2024 ortho shows bare paving there. A cut of the house outline + 0.6 m left the shed standing over
  the new front: the cut takes a box in front of the lane face too (keeping the neighbour's tegole eave at u 6.1).
- The long thin dark lines in the sky over Cas'Arte in the renders are the Monte Lema cable car's ropes far away (they
  were hidden behind the old shed): not geometry of the step. Probe for long triangles before chasing such a line.
- Render cameras 20 m out in the narrow lanes of Sessa ended inside the houses across the street: 6-7 m there.
- michi saw "a line over ALIMENTARI" (Sessa): the letters were placed by the street height alone and crossed the
  first-floor string course (a band 0.12 m proud, in front of letters at 1 cm). They now sit between the shop window
  heads and the band; the windows were made lower to leave 0.6 m. Check a sign's height range against every band,
  cornice and opening head of its facade.

## Shops of group D by hand (negozi_d.py, thread "Modellare a mano i negozi di Bioggio e Manno", 2026-12-20)

- michi "anche tutti i negozi": group D = Bioggio (butcher, La Posta -> LA PASTA), Manno (Creale -> CREALI, Brico ->
  BRICKO, Tromeco -> TROMECA, Schlup -> SCHLUPP + tool hire, Motomix/KTM -> MOTOMEX/KTN), Gravesano (Lidl -> LIDAL, the
  supermarket -> MERCATO VEDEGGIA), Cademario Dorfladen -> DORFLADIN, MAFF at Mugena -> MOFF. Photos: foto_negozi_d.yml
  -> DRAFT release foto-negozi-d (Brico, Lidl, Gravesano and Cademario have no open photo: reconstructions from the ortho).
- One shape group per village (nd_bioggio, nd_creale, nd_manno, nd_gravesano, nd_cademario, nd_moff), not one for all:
  run_step puts a group's origin at the mean of its sites (km away from each with one group, culled by render3d).
- Two kinds of site: a building rebuilt (cut + new solid) and a shop front on a kept building (Front: cut only a strip in
  front of the wall and the old automatic shop front, prop_outline()/OLD). case_kit.run_step now takes prop_outline()
  (another polygon for the props/ groups) and KEEP_WALLS: the first Front run cut a tall wall triangle of the butcher's
  row (centroid 0.1-1.8 m out of the facade line, a step between two houses) and left a slot up to the eaves.
- render3d's shot(near=...) is the RADIUS of the meshes drawn, not the camera's near plane: near=0.3 drew terrain only.
- First Gravesano cameras were put in the frame "in front" of LIDAL: the two supermarkets face each other across an 8 m
  lane, so the camera stood inside the other hall. Check camera spots on the ortho with both outlines drawn.
- A shuttered window cell (transparent round the shutters) needs the cut-out material (mp_kit_cut), not mp_kit_atlas.
- Signs: _fit() shrinks a font until the text fits its cell; atlas 4096 with an assert on the bottom (put() does not check).
- The butcher's front had G0 hard-coded 1.6 m under the pavement (310.3 vs 311.8-312.3): the awning hung at knee
  height (michi: "è troppo basso"). Check every hand-set ground height against Tops before rendering (the other
  fronts were 0.4-0.7 m over it).
- Plants and objects are the game's only: Italy clutter/planters as TSStatics (street_life model paths), bushes and a fan
  palm as forest items (vanilla_plants.write_items). Not tested in game.

## Shops of Novaggio by hand (negozi_novaggio.py, thread "Modellare a mano i negozi di Novaggio", 2026-12-20)

- A photo workflow copied from foto_giro2.yml with sed kept reading ../verifica/giro2/foto_stamp.txt (only the full
  path was replaced): the first run uploaded the giro2 zips to foto-negozi-novaggio. Grep a copied workflow for every
  path of the old one, and let it delete release assets not named in its own stamp.
- Per-shop Mapillary crops aimed at one point were mostly walls in the narrow lanes (the pano poses are metres off):
  site_photos.py SITE_PANO_RAW=1 keeps the whole equirectangular panoramas; turn them towards each shop locally.
- Render cameras at the pano poses ended inside houses; put them out along the shop wall's normal at the first point
  not under any roof (roof triangles buffered 0.6 m).
- Four shops in the lanes west of the church (pharmacy, butcher, Crai, the bakery's back) have no open photo at all:
  dressed from the orthophoto as the other shops. The post office is a house with plates, not a shop front (the level
  had drawn LA PASTA as a big black shop window).

## Shops of Magliaso, Pura and Agno by hand (negozi_c.py, thread "Modellare a mano i negozi di Magliaso, Pura e Agno", 2026-12-20)

- Of the 7 shops of group C three were already hand-made by other steps: the Magliaso "alimentari" w465494135 is the Eni
  shop (distributori_magliaso), La Posta of Agno n392430275 sits in the FLP station (agno_flp, "LA PASTA"), Salone Dolly
  is pura_cantonale's house h9a (only a "SALONE DALLY" board added to its spec). Look up an OSM id in the other steps
  (their ids, frames, shopfronts.HANDMADE) before modelling it again.
- The released nightly v3.4 zip is .cdae only: the "before" for renders was the v3.1.2 zip + the nearby hand steps
  (da_renato ... pura_arrivo, about 10 min); distributori_magliaso needs rasterio (pip install it first).
- A pura_cantonale-spec facade runs a -> b with its OUTSIDE on the side (b - a) turned +90 deg: written the other way
  the windows still look right but every sign reads mirrored ("ortsilgaM airettenaP"). Check one sign per facade.
- A region whose outline stops inside a house's wall recolours only the triangles whose middles it holds: the orange
  house at the Agno bend came out half orange, half the new tone, in steps. Take the facade line from the wall
  planes to the next house's corner (walls.py style listing), and give a neighbouring house in the same region a zone.
- The engine's cut takes every non-building shape under the roofs, the solar panels of house_pv too (the panetteria lost
  its PV): pura_cantonale_step(keep_shapes=("house_pv",)).
- auto windows left four walls of the istampo house bare (it stands 4 m sunk into the ground and a flat roof next door
  covers half of one side): after a region run, orbit every house in renders and give bare walls spec facades.

## All the remaining shops by hand, group B Caslano (negozi_caslano.py, thread "Modellare a mano tutti i negozi", 2026-12-20)

- The list of the shops still on shopfronts' generic signs (OSM shop=*, bank, pharmacy inside area.polygon and
  shopfronts.swiss_area, minus HANDMADE and the steps that cut them by box: caslano_giro2, bioggio) is in
  /mnt/project-files/negozi_tutti/lista.md: 49 places in 5 groups. Two "shops" were fuel-station shops (Mio = the
  SOCAR at Caslano, w390335780 = the IP / Euro Service on Via Cantonale): they belong to the fuel stations thread.
- The photo workflows foto_negozi/ponte/strada.yml listed every thread branch one by one in branches-ignore, and each
  new thread branch fired all three at its first push: they now ignore the glob `claude/project-thread-*`.
- Mapillary has photos of only one Caslano shop (Farmacia San Luca at the Via Golf roundabout); the others come from
  the ortho crop and the level's own walls.
- The facade "z0" read from the survey walls was the wall FOOT, 2.8-3.7 m under the street at all eight shops (the
  buildings stand sunk into the ground): the first run put every shop front under the pavement and the render
  cameras (z0 + 1.7) under the road. Read the street height from the paved up faces 0.8 m in front of the facade
  (magliasina_caslano.Tops) before placing a ground floor.
- A spec facade with items takes no "auto" windows (spa.House.auto skips walls a facade covers): the first run left
  the upper floors of the fronts bare plaster. Give a front with only ground-floor items "keep_auto": true.
- A sign behind a wall step: the florist's wing front is two planes, and the right half of its sign stood behind the
  forward one ("Ci vuole un fio"). An awning whose lower edge (z - drop) comes down over a sign hides its first letters.
- A 1200 px cell in a dr.Atlas(1024) ran off the atlas: the Nautica fascia read "CANTIERE NAUT  NAL". Size the atlas
  for the widest cell.
- pura_cantonale.Facade draws text right only when the viewer facing the wall sees u (a -> b) run to the right, i.e.
  out x t > 0 (n_x t_y - n_y t_x > 0). The KRAI front had it the other way and its board read "IARK": check the sign
  of every spec facade, and swap a/b (u -> L - u for the items) where it is negative.

## Restaurants and bars by hand (ristoranti.py, thread "Modellare a mano ristoranti e bar", 2026-12-20)

- 60 places of OSM (amenity restaurant/cafe/bar/pub/fast_food/ice_cream) stand on the Swiss side inside area.polygon;
  shopfronts.HANDMADE lists the ones other steps built, but golf_club and battello (Debarcadero) never added theirs:
  grep the steps for the place's name too, not only for its OSM id. 58 left.
- foto_ristoranti.yml was made from foto_giro2.yml with sed on the absolute stamp path: the run step reads the stamp by
  a RELATIVE path (`../verifica/giro2/foto_stamp.txt`), so the first run (35 min) fetched the 13 giro2 sites again into
  the new draft release. grep a copied workflow for every name of the old one before pushing it.
- The v3.4 nightly zip holds .cdae only: render and run the step on opt_A (Collada) of the optimization-test pre-release.
- Village blocks: the level's roofs union into blocks of 1,000-1,800 m2 round many places (Novaggio, Agno, Ponte Tresa,
  Breganzona side): such a place is "modo": "facciata" (only the ground floor front, sign, awning, terrace on the
  block's wall line), not a rebuilt house.
- Rebuilding every place as a box from the minimum rectangle of its roof outline made L-shaped houses, annexes and
  canopies one big block, and flat-roofed blocks gabled. Only simple houses are built again (roof outline over 85 % of
  its rectangle, under 380 m2); the rest keep the level's house and get only a ground-floor front on its wall
  (`"modo": "facciata"`). The front line from the roof outline was 0.2-1.5 m off the wall: snap_fronts moves it onto
  the old wall faces and takes their vertex colour for the plaster (rgb = colour x the plaster texture mean 226).
- A block front first cut the old walls by centroid up to the ground floor's top: the level's walls are single
  triangles from the foot to the eaves, so the cut opened holes up to the first floor (Osteria Busgnone). The skin
  stands 6 cm in front; only openings, sills and shutters are cut there, the block's plaster stays.
- The awning valance's name read mirrored ("AOARAS", "ATTEHGAL"): its quad runs against the frame's u. Italy's
  picnic table (italy_clutter_pwood_table) has its benches: two more benches beside it stood across it.
- Render cameras put 14-20 m out from a front by rule stood inside walls and roofs in about a third of the views
  (village cores): take them from an AI road point in front of the place (mkcams in the thread's scratch).
- Nightly of 2026-12-20 afternoon (michi "metti tutto in una nightly"): 8 branches (5ikd21 kgm15x 5e0rlo xe2m5p zmzn2b
  cig2xk 6melgv 243lvb) on pnyd0l. The union resolve left 7 stray `}` inside shopfronts.HANDMADE again and 9
  branches-ignore lines in each old foto_*.yml (YAML keeps only the last): rewrite both by hand after every union.
  Four branches (negozi_ovest/d/novaggio/caslano) added their FINISH row but not their nightly_v34.yml STEPS line:
  compare the two lists after a merge. vanilla_plants moved after ristoranti, so the shops' case_kit trees become game plants too.
- Nightly publish 3 in game (michi 2026-12-20): 16 hand-made sites without walls and roofs (only the decor windows and
  doors floating) and a pink "NO Mesh": vanilla_plants._rewrite sliced each geometry with offsets of blocks matched
  INSIDE the geometry string minus the geometry's start in the file, so every rewritten DAE had a duplicated tail and a
  stray </triangles> (invalid XML). compile_shapes could not parse them and left them as .dae; the game could not load
  them either. The local test only counted triangles: after any DAE rewrite, parse the output (xml.dom.minidom) and
  run dae2cdae.compile_bytes on it, and list the .dae left in a compiled zip (only forest shapes should stay .dae).

## Procedural houses from the hand-made ones (case_auto.py, catene.py, thread "Generare gli altri edifici dai modelli a mano", 2026-12-21)

- dati/facade_colors.json (the plaster colours facades.py gives every house) was measured by sv_facades.py on Street
  View panoramas: never feed it to a new step. case_auto draws the tones from the 37 hand-made specs (pura_cantonale,
  negozi_c, negozi_caslano, scuole_paladina_agno) by GWR period.
- Drawn evenly, the hand-made tones (mostly new white houses) turned the old cores white-grey in the first Pura run:
  coloured tones are weighted up per period (case_auto.COLOUR_BOOST).
- The engine's door at 1.5 cm in front of the facade plane hid behind the plinth band (facades.PLINTH_OFF 1.5 cm):
  only its frame showed. The pieces' plane stands LIFT 2 cm in front of the wall.
- Tiles of 512 m with a near level "to 140 m": the game picks a detail level by the distance to the TILE'S MIDDLE, so a
  house at a tile edge is 360 m from it and never gets the near level. 128 m tiles (two levels: all pieces, then no
  metal frames/sills/pipes, which are 3/4 of the 3.9 M triangles).
- Colours from Mapillary 360 panoramas (mly_facades.py, case_auto_colori.yml): 7,027 panoramas, 1,652 near houses, 304
  houses "measured", but the debug crops (draft release foto-case-auto) put most projected wall points on the road, the
  sky and bushes: Mapillary's computed poses are metres and degrees off. Not used; a colour needs a fitted pose
  (street_pose.py). Look at debug crops before trusting any projection of photos.
- Pura (the test box) has NO Mapillary panorama at all; the first test run found 0 and looked like a bug.
- catene: shopfronts' Place / sign_image give the parodies (BRANDS) for free. A store's "flat roof" by the spread of
  its wall tops failed on stores with a lower annex (Coop Agno 272.8-280 m): the main height is the top with most
  perimeter within 0.6 m (>= 40 %), and no wall point may rise 0.8 m over it (a gable shed got a band across its roof).
  Text quads: seen from the outside n of a ccw ring, left to right runs along +t (a first "fix" mirrored them).
- Billboards (cartelloni.py): Mapillary's map features over the level have NO object--billboard, only 563
  object--sign--advertisement, which also takes shop signs on facades; 455 of them lie outside the level's roads
  (Italy, Lugano). Boards stand only at points over 4 m from any wall and within 18 m of an AI road (68 spots, 80
  boards). The chains' own icons (IKEA oval, Toyota ellipse, McDonald's arches) read as the real marks on a 2.7 m
  poster: those brands are left out of the posters.
- The "grey frames" in front of a block at Agno (michi, cartelloni render, ~2250,390): posts of 13 m that roof_posts
  stood under the roof of a 4-storey block (a roof piece at 286.7 m reaching out over ground at 273.5) plus
  facade_relief's cladding and beams on them: a portal frame in front of the facade. They are part of the building
  shapes since v3.1, so a facade_relief fix alone (sloped parapets, ramps: tried first, changed nothing there) could not
  remove them. roof_posts.POST_MAX 7.5 m (no posts under higher roofs) and finish step tall_posts (after
  facade_relief; in nightly_v34 after forest_props, before lod) remove the columns over 8 m from the bld shapes and
  their relief cladding/beams: 1,263 posts on v3.1.2 (8-20 m), and the slabs of roof plan they held (more than 1 m out
  from the walls, at the posts' height: 317 pieces, 1.2 ha). A first slab rule also took the LOW canopy roofs beside
  the posts (4 m, on their own posts) and left their posts standing bare: only slabs within 0.8 m of the posts' top go.
  michi's second comment ("cos'è sta roba strana") was the roof's overhang with its parapet and coping, drawn as a
  floating frame because render3d drew the flat roof one-sided: render with roofs_two_sided run first (the nightly
  runs it last), or a render shows a frame where the game shows eaves.
  Before blaming a step for a shape in a render, list the triangles there per shape AND per material.
  facade_relief is not in the nightly chain: the v3.1.2 relief ships as it is, so a fix there reaches a nightly only
  if the step is added to STEPS_A.

- Colours too uniform (michi 2026-12-21, "più colori diversi e vari, come a Pura"): Style.pool took the tones of the
  house's GWR period alone, and "late" and "new" had ONE hand-made house each, so every house of that age got the same
  tone. tone_pool now mixes every hand-made tone (own period x3), COLOUR_BOOST is higher (old 2.4 ... new 1.3: about
  two thirds of the old/mid houses coloured, Pura's hand row is about half) and vary() gives each house its own shade
  (hue +-0.015, saturation x0.8-1.25, lightness +-5 %). Check the pool size per period before trusting a per-period draw.
- nightly_v34.yml test mode, first run (50759917489): build, compile and pack OK (map 1.56 GB + skin 1.05 GB), but
  `gh release create case-auto-test --draft --target "$GITHUB_SHA"` answered HTTP 403 "Resource not accessible by
  integration" and nothing was uploaded; the same call without --target (nightly-v34-test) works. Dropped --target.

## Pale rock cuts and giant hedges on the Magliaso-Pura climb (rock_faces.py, tall_hedges, 2026-12-21)

- michi's v3.4 screenshots (time trial Magliaso-Pura): whole slopes of pale blue-grey "flagstone" rock, ~3 times as bright
  as the mossy ground beside them (130,144,160 against 39,59,32 sampled in the screenshot). It is the skin's own rock
  (mp_steep_rock: own texture of mean 180 x vertex colours ~0.46): in the cloud render the bank earth matched the base
  colour map (72,75,52 vs 68,75,48) while the rock stood at 118,120,104. michi: "guarda come sono costruite le cliff di
  BeamNG". Italy builds its cliffs from ~30,000 italy_rockface_* meshes (tall_wide 13 x 5 x 13 m, tall_narrow,
  short_wide, 4 boulders, 3 small) as FOREST ITEMS, turned every way (tall_narrow's up row has a median z of 0.06),
  scale 0.9-1.5, sunk in the slope. Finish step rock_faces lays the same meshes on the skin's rock faces (one per 3.2 m
  square with 3 m2 of rock; slabs with their thin y axis along the face normal, boulders turned at random; PROTRUDE
  0.15-0.55 m out of the face; none within 0.9 m of a road/yard/wall/building surface over it) and points mp_steep_rock
  at the game's t_dirt_rocky (the terrain's Rock layer, mean 121). On the Magliaso-Pura box: 8,459 pieces, 10 s.
  Forest items read the ROWS of rotationMatrix as the local x, y, z axes (Italy's own items and render3d._frame agree).
- Reading Italy's rock DAEs: they hold several LODs (nodes *_L<px>) and a collision mesh; take the node with the highest
  L number and its own <matrix>, and the POSITION source through <vertices>, or the bounds come out of another level.
- render3d draws Italy's rocks only with a scratch patch (the DAEs copied off the PC into render3d_models.MODELS) and
  has no stand-in for t_dirt_rocky (scratch: the gravel one): the skin's colour in the renders is not the game's.
- The giant box hedge by the yellow house (548,-978) was vegetation.py's photo hedge: cypress_hedge_3m scaled by
  h / 1.69 m up to 2.5 (a 7.5 x 4.2 m clipped box); 890 of the 1,356 hedge items of v3.4 were over 1.3. Over
  vanilla_plants.HEDGE_MAX_S (1.3, 2.2 m) the build now places shrubs, and finish step tall_hedges turns such items of a
  built level into Italy's fluffy_bush of the same height (at most 1.8). render3d draws hedges as round bush proxies:
  the change cannot be seen in a cloud render.
- Tuning rock_faces in renders: slabs (short_wide, tall_*) laid on the gentle rock faces (most of the skin's rock is
  47-56 deg) read as flat stone plates tiled over the slope; boulders sunk to 0.15-0.55 m out of the face vanished in
  it. Now only boulders under SLAB_DEG 56, tall pieces over TALL_DEG 64, boulders 0.5-1.2 m out (BOULDER_OUT).

## v3.5: steps on compiled shapes, far levels (perf_far.py, road_lips.py, 2026-12-21)

- A released level or nightly holds `.cdae` shapes, not `.dae`: a step that filters on ".dae" does nothing there and
  prints no error (road_lips did). Read them with cdae.decode, write them back with cdae.encode_raw (exact inverse).
- road_lips kept every decoded road tile and all its new bytes in memory and was killed on a 15 GB machine: read,
  change and write one tile at a time.
- Order: perf_far after compile_shapes (it only reads `.cdae`); road_lips before any step that drops road skirts.
- perf_joints (walls between two paved pieces): a neighbour that only exists 1 cm beyond the edge may be a sliver, and one
  can lie up to 2 cm under the wall's own top: both left visible holes until rays were traced from the removed walls. Ask
  for the neighbour at 5 and 30 cm too and compare with the wall's top. Rays need the terrain, or walls under it look
  visible. In the far level the gain is 2-4 % and some walls show: only the finest level is cleaned.
- BeamNG offers no occlusion object known to hide a TSStatic (searched 2026-12-21, not tried in the game): none added.
- road_lips, first version: it sloped yards into ramps, folded 74,036 faces over and hung feet in the air. Only the
  carriageways now, lips up to 45 cm, and the finished triangles are checked and taken back where they come out wrong.
- rock_faces: `CLEAR_MATS` does not know `mp_path_dirt` (footpaths), so rocks stood on paths. Adding it there moves all the
  later rocks (one random sequence): settle() filters afterwards instead.
- Spawn points: info.json needs `preview` (a file in the level folder) and `translationId` per entry. Without, the game asks
  for `<level>_preview.png`, which we do not have (ours is .jpg): a broken picture.
- perf_stream: a simulator that shares the loader's distance formula cannot find an error in that formula. The formula
  ignored Mesh Quality ($pref::TS::detailAdjust, 2 on Ultra): the loader reads it now. The detail sizes in our files
  assume PIX_K = 1000; the far-tree test in the game points to 5,600-7,900, so the game draws fine levels much farther
  than planned. Measure it in the game before tuning lod/perf_models/perf_distance further.
- perf_stream: a far copy needs its night colour (instanceColor) before registerObject; the game is paused through
  simTimeAuthority.pushPauseRequest, not pause(), or a menu's own pause is cancelled.
- Faces buried 0.30 m can still show from afar where the game draws the terrain coarser: perf_hidden checks grids 2, 4
  and 8 times as wide.
- perf_joints took half of the sides of 241 tall faces (bridge piers): their upper edge lies under the deck, like a joint
  between two pieces. A wall taller than 0.8 m stays now. Only a check of the finished level against the old one found it.
- rock_faces changes the picture of the near rock; the far skin levels carry the rock in their vertex colours and came out
  twice as bright: coarse_rock() darkens them once.
- `foto_*.yml` start on every new branch that is not in their branches-ignore list: add a new branch there first.
- level_check.py looks at the finished level in the nightly before it is packed; a fault stops the run before publishing.
- perf_wear (road wear cut into smaller tiles) was built and left out: 16 % fewer wear triangles in view for more draw calls, and
  the wear materials write depth, so pieces that overlap can show holes. perf_view sorts by layer and cannot show that.

## v3.5 stutter: the cost of a streamed object (thread "Togliere gli scatti dalla v3.5", 2026-12-22)

- The v3.5 nightly had ~1,400 frames over 50 ms in 15 min (v3.4: 51). First guess (coordinator): every scene change
  costs a frame of its own. WRONG: streambench.lua (a console tool in the mod, one step at a time with quiet frames
  between) showed hide/show, deletes and a second copy of a shape already in memory at ~9 ms (quiet frame 8.5). The
  cost is the engine loading the shape of a new STATIC TSStatic: ~200 ms, the same for a 40 KB or a 2.5 MB file, for
  a hidden object, with castShadows 0 and with the physics paused; the Lua call itself is ~6 ms, the cost lands in the
  next frames. Delete the last object of a shape and it is freed: made again, 200 ms again.
- The same shape made with dynamic = true costs 27 ms. Dynamic objects stay out of the question as a state (the Ticino
  lag of 2026-10-30: drawn in every shadow cascade); stream.lua DYN_SWAP makes the object dynamic and replaces it by a
  static one SWAP_FRAMES later (shape already in memory). M.ATOMIC (far copy hidden in the frame of the near object)
  came from the wrong guess and saves little.
- The bench's "bisect" (systems taken out of the scene one by one) measured only the copy of a far shape, which was
  cheap with or without them: a bisect must repeat the expensive step, not a cheap one.
- DYN_SWAP does NOT work (PC test 2, 2026-12-22): a static object costs ~200 ms even while a dynamic one of the same
  shape stands in the scene (statafter 200, after a second dynamic 207), and so do flipping dynamic to false on a live
  object (211) and useInstanceRenderData = false (195). The cost belongs to the FIRST static object of a shape, the shape
  being in memory for a dynamic one does not help. Dynamic load 8.8 ms; 40 shapes standing: 9.6 ms a frame static, 9.0
  dynamic. Next: DYN_ALL (stay dynamic) and NOSHADOW_R, measured on driving laps (setMode static/dyn/dynlow).
- DYN_ALL (near objects stay dynamic) is the fix (PC lap Magliaso -> Agno, 240 s, 2026-12-22): frames over 50 ms
  static 313 / 422, dyn 9, dynlow 8; mean fps 70 / 63 -> 94; 1 % low 4 -> 34; private RAM 18.6 -> 16.0 GB; VRAM equal.
  The Ticino rule "never dynamic" (2026-10-30, Lugano 14 vs 83 fps) did not hold here: measure, do not carry a rule over
  between maps. Shadows off on small pieces (dynlow) gained nothing. Night windows (instanceColor) light the same.
  The AI hitting a house at the lap start (1504,-905) happened in static too: not the stream.
- streambench.lua lives in beamng/verifica/scatti_v35, not in the mod: package.py and nightly_v35_lua.yml zip every
  file of lua/ge/extensions/magliaso/.
- A C++ crash in o:delete() of a TSStatic that copied a far object's shape (bench step deldup, at Agno): never seen in
  the streamer, which deletes only near objects.

- Orange blocks on the rock cuts of the v3.5 nightly (~2135,108 towards Agno; 20 "[NO-MATERIAL] Unable to find material
  mapping to: italy_rocksface" in beamng.log, 0 in v3.4): rock_faces placed Italy's italy_rockface_* shapes as forest
  items, but their material is defined in levels/italy/art/shapes/rocks/main.materials.json, which the game loads only
  with Italy. A level may use another level's SHAPES and textures, never its materials (italy_mats.py says so since
  v3.0): every game model a step places needs its materials copied into the level. rock_faces.piece_material writes
  Italy's definition (textures in /assets, global) into art/forest/main.materials.json; nightly_v35_lua.yml adds it to a
  built zip. Grep beamng.log for NO-MATERIAL after the first load of every nightly that adds game models.
- The AI car hitting a house at the start of the v3.5 lap (1504,-905, 3.8 m left of the car) is the spawn point, not the
  streamer: 1 of 3 starts clean in static, in dyn and with the streamer off alike (near objects have collisionType None).
  The AI start from the Magliaso village spawn hits that house about 2 times in 3: start test laps from Agno.
- Final 15-min lap, same six villages (2026-12-22, the main PC), v3.4 / old v3.5 / v3.5 with DYN_ALL: frames over 50 ms
  51 / 1404 / 37, mean fps 70.4 / 67.0 / 91.9, working set max 16.3 / 14.9 / 11.2 GB, VRAM 7.9 / 4.8 / 4.8 GB, load
  140 / 88 / 91 s. Published as the nightly by copying the zip tested in game from the draft case-auto-test
  (nightly_v35_lua.yml "publish <size>"), not by patching again: a second patch run gives other bytes (zip times).

## Hill climb level (cronoscalata.py, thread "Creare il livello della cronoscalata Magliasina", 2026-12-22)

- A second level, magliasina_cronoscalata, is cut out of a RELEASED map (time trial 001 + 1.2 km corridor, 4096 m
  terrain window), not built: 32 s, 0.77 GB zip instead of 2.6 GB. Leaderboard sync needs only the same mission id
  tail (`timeTrial/001-Magliaso_Pura`) and the same checkpoints: tempi.lua takes the route from the mission id and the
  worker never checks the level. The mod's Lua is copied as mngcrono_* with LEVEL changed, so the main map's Lua
  (active only on /magliaso_pura/) and the hill climb's never run twice.
- The launcher lives only on main (beamng/launcher), the v3.5 pipeline only on the thread branches: launcher work for a
  branch feature goes on its own branch from main (claude/project-thread-lohfft-launcher).
- The workflow's first run died on `python -m pytest` (pytest is not on the runner): install it with numpy.
- A fourth tab (Cronoscalata) left the settings button no room: its word was cut to "Im". The button is now the gear
  alone with a tooltip. Look at every launcher screenshot after adding anything to the top bar.
- Every time trial is a level of its own (cronoscalata.RACES, 2026-12-22): each needs its OWN script folder
  (lua/ge/extensions/mngcronoN, scripts/mngcronoN_*), or two of these zips in mods share a file path and the game
  mounts one zip's tempi.lua (with the other level in it) for both. No level name may start another one: the
  launcher tells a level's zips by that prefix.
- Mission 005 (rally stage) was merged after v3.6 and is in no map zip: the hill climb workflow takes it from
  beamng/cronoscalata/missions and writes its road with perf_race, whose imports need scipy, pyproj and pillow (the
  first local run died on each in turn). The next full map build must take 005 in as well.
