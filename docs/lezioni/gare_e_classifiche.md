# Time trials and leaderboards

races.py missions and the leaderboard (game Lua, worker, launcher).

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Time trials (races.py)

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
- A route given as waypoints in local coordinates (005, the rally stage, 2026-12-21): a waypoint read off a map by eye
  that lands next to a village lane makes the shortest path run up the lane and back (out-and-back spurs at A Banghes
  and on the west road in the first try). Plot the resampled route over the AI roads (with heights) and put every
  waypoint ON the road it should follow before trusting the length.
- make_routes.py rerun on the v3.4 level gave different checkpoints for 001-004 than the missions shipped in the zip
  (the AI roads changed since the missions were built): the server must keep the entries of the missions players
  have. Add only the new route's entry to routes.json, unless the release ships rebuilt missions.

- A route added to races.py is NOT in the next nightly: nightlies patch a released zip and never run `races`. 005 was on
  main and on the server from 2026-12-21 but in no map zip (v3.5, v3.6 nightly) until race_ground (2026-12-24). A new
  route needs its folder in beamng/dati/missions (the same files as in the server's routes.json) and race_ground +
  perf_race in the nightly's chain.
- Steps that move the asphalt leave the missions' heights behind: run race_ground after them. Checkpoints stand 0.10 m
  over the drawn asphalt because the AI roads do: that is no fault to mend.
- 005 is the special stage "Malcantone" (ES 3-5, 12.42 km, driven twice) of the 28th Rally del Ticino, 18/19 September
  2026: the rally has no other stage in the Malcantone. Ours is 12.2 km: read off the map's grid, the real finish is about
  150 m further on. Moving it changes the checkpoints: a new route for the server, and the level of its own cut again.
- The wayside cross michi wanted in the middle of the junction at Bedigliora's scuola media (-1738, 1602) stands on 005's
  line: about 3 m of asphalt are free on either side.

## Leaderboards (beamng/classifiche, launcher 1.4)

- Read from the game's own Lua on the main PC (0.41, lua/ge/extensions): gameplay/race/race.lua calls the hooks
  onRaceStarted / onRacePathnodeReached / onRaceComplete / onRaceAborted with {race = self, time = self.time}; the
  driven mission is gameplay_missions_missionManager.getForegroundMissionId() = "magliaso_pura/timeTrial/<id>".
  A recovery (handleRecover) puts race.time BACK to the checkpoint's snapshot and the mission adds recoverPenalty
  (5 s): a recorded time is race.time + recoveriesUsed x 5. The car's class is the game's own
  gameplay_vehiclePerformance.getClassFromVehId (D C B A S X, from the config's "Performance Data"); a car with parts
  changed in the game has no .pc file to read it from (tempi.lua puts it in X). hashStringSHA256 exists in GE Lua.
- The time trial's car starts 15 m before the start line (races.START_BACK), so the start line can arrive as a
  pathnode a few seconds into the run: the first server version accepted only n-1 or n splits and would have refused
  every real run ("splits_count"). It now takes n-1, n and n+1 (with the start line). Check a new check against the
  real hook order before deploying it; no run of the real game has been through the server yet (2026-12-20).
- The Lua checksum is no protection (the key is in the open source): it only stops hand edits of tempi.json.
- Site: a <select> with long option text (route name + direction + drivers) grew the Ukrainian page to 586 px on a
  390 px phone. Give selects a width with max-width 100%, and check scrollWidth at 390 px in every language.
- The worker is tested locally with wrangler dev + a local D1 (npm wrangler 4 works from the cloud container; its
  calls to workers.cloudflare.com are refused by the proxy and do not matter). Deploying needs michi's Cloudflare
  account: secrets CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID, CLASSIFICHE_ADMIN_TOKEN (classifiche_deploy.yml).
- PowerShell Start-Process -ArgumentList joins the list with spaces without quoting: a nickname "CI Pilota" reached the
  launcher as two arguments, and the first leaderboard test failed with nickname_format. Use one-word test values.
- First deploy on michi's new Cloudflare account (2026-12-20): `wrangler deploy` in CI stopped with "You need to register a
  workers.dev subdomain" (it asks interactively and answers no). classifiche_deploy.yml now PUTs
  accounts/<id>/workers/subdomain first (magliasina). The new subdomain took more than 2.5 min to answer: the smoke test
  waits up to 10 min. The worker is https://magliasina-classifiche.magliasina.workers.dev; the cloud container cannot
  reach it (proxy 403): check it from a workflow. A commit made by a workflow's GITHUB_TOKEN starts no other workflow:
  launcher.yml now also triggers on deployed.json, but the bot's commit of it does not start it; push something.
- worker/test/run.mjs counted the routes by hand (8 = 4 x 2): adding route 005 failed the deploy's test step and the
  worker was not deployed (2026-12-21). Update the count with every new route.

## Hill climb levels (cronoscalata.py, from 2026-12-22)

- Each time trial is also a level of its own, CUT out of a released map (the road of the race + 1.2 km, a 4096 m window of the
  terrain), not built: 25-30 s a race, 0.5-0.9 GB a zip. Not for the map alone: once a fix is in the stable version these five are cut
  again from it (michi, 2026-12-22). Start: `beamng/cronoscalata/stamp.txt` "<release tag> <map zip> [corridor]".
- The leaderboards need only the same mission id tail (`timeTrial/001-Magliaso_Pura`) and the same checkpoints: tempi.lua takes the
  route from the mission id, the server never checks the level.
- Each level needs its OWN script folder (`lua/ge/extensions/mngcronoN`, `scripts/mngcronoN_*`): two of these zips in mods must not
  share a file path, or the game mounts one zip's tempi.lua, with the other level in it, for both. No level name may
  start another one: the launcher tells a level's zips by that prefix.
- The road of the race comes from `stream/races.json`, written by perf_race: a released map without it there (005 before v3.6) stops
  the cut with a KeyError. `--mission <folder>` adds a mission that the map does not have.
- The levels cut from v3.5 had no undergrowth: the forest kept its 329,208 plants (001), but the cut copied only the shapes named by
  the scene and the stream, and the 94 shapes of the undergrowth stand in `art/forest/managedItemData.json` alone. Nobody saw it,
  the report counted plants and not their shapes (found on 2026-12-24 by reading the report beside the folder). Now
  `plant_shapes` adds them; the report says `own_shapes`.

## The Malcantone's time trials in both maps (2026-12-29)

- Mistake: only 005 had been taken into the Ticino, under another name ("Malcantone"), and 001-004 were missing there, so michi found
  the climbs of the two maps different ("quelle del Malcantone le voglio tutte"). The Ticino holds everything the Malcantone has.
- One source: `beamng/dati/missions` (001-005, the files of v3.6.3). The Ticino's base takes them (`races.py` SHARED, only the heights are
  put on its own roads) and `race_ground.py` puts them into a Malcantone level that lacks one or runs it another way. Change a
  route there and nowhere else. A changed route needs a NEW id: under the old one the server mixes or refuses the times.
- Same id and same checkpoints = one leaderboard for both maps, no time is lost. `test_races.py` compares the missions, the server's
  routes, the names of the launcher and its two lists.
- False alarm: 003 seemed up to 400 m off the Ticino's roads because the check had read only a window of the map. `races.py check
  <roads.json>` reads them all: 0 positions without a road.

## Hill climbs and rally stages of the Ticino (beamng/ticino/races.py, 2026-12-26)

- 12 hill climbs (ids 1xx) and the stages of the Rally del Ticino since 2002 (2xx), plus all of the Malcantone's own (above).
- The missions are FROZEN in `beamng/ticino/dati/missions/timeTrial`: `races.py make <roads.json> [ids]` writes them once from the
  base's `ai/roads.json`, the base only copies them and puts the heights on its own AI roads (`install`). Working a route out again
  on newer roads moves the checkpoints and the server refuses the runs. `races.py check <roads.json>` tells whether the frozen
  ones still lie on the roads of a new base: run it when the zones are rebuilt. The set made on the v38 roads fits the
  published base of 2026-12-24 too.
- After `make`: `python3 beamng/classifiche/make_routes.py ticino`, copy `dati/races.json` to `beamng/launcher/Assets/ticino_races.json`
  (tests/test_races.py fails otherwise), deploy the worker.
- The server took at most 64 splits a run ("format"): Nara has 83 checkpoints, three laps of Isone 69. Now MAX_SPLITS 160.
  Found by sending a made-up run of every route to a local worker (test/run.mjs), not by reading.
- A waypoint beside the road snaps to the side lane next to it and the route goes there and back. `make` prints "over itself N m" (0
  for every route without laps) and the climb over 15 m steps showed a start on a ramp (28 %, Paradiso). Always look at the plot.
- The cheapest way over the graph is not the old road: Airolo - Gotthard took the new pass road up to Motto Bartola and only then the
  Tremola; Bosco Gurin ended 1.5 km before the village because the spawn point "Bosco/Gurin" stands there. Compare the end's
  height with the real place's (1,319 m against 1,500 m).
- Lengths of the real stages were enough to place most of them: Nara 24.46 km ends on the junction of Olivone, Penz 6.57 of 6.6 km,
  Isone 6.7 km a lap. Guesses: the end of Valcolla Mini, the loop of Balerna. Not traced for lack of a course: Monte Ceneri
  (2007-2011, inside the barracks), Mendrisio San Martino and Rancate (2002), the short stage of 2023.
- 1xx/2xx of the Ticino need no translation in the launcher: their names are place names, from the catalogue.
- `copy_scripts` gives the mod's Lua files names of the race. A new one in `lua/ge/extensions/magliaso/` without `local LEVEL = ...` stopped
  the cut ("no LEVEL line", gomme.lua, found 2026-12-24 before v3.6.1), its name must be in the renaming pattern, and files under
  `lua/vehicle/extensions/magliaso/` were not copied at all. Test: `test_cronoscalata.py`.

## The same races in the Godot game (2026-12-31)

- `python -m shared.races` writes `godot/game/race/races.json` out of the frozen missions, `race_lines.json` and `races.json`. Run it after any change of a
  mission: `shared/tests/test_races.py` fails when the two games differ. Times are not comparable with the BeamNG leaderboards (other cars).
- A line of whole metres has pieces of up to 540 m. Looking for the car's place only in pieces that begin within 80 m of the last one stopped it for
  ever before a long straight (Monte Brè, 1,199 m): keep the metres driven, not only the piece.
- The line of an AI road is the middle of the carriageway: it runs through pedestrian islands (Giubiasco, 157 m) and the flower bed of Pura
  (001 at 1,257 m, 209 at 532 m). A test driver that follows it hits their signs; a player goes round them.
- `godot --fixed-fps 120 --headless` drives a climb of 7 km in 40 s: `tests/race_test.tscn` is a cheap check of a whole road for things that stand on
  it. Three at a time in the cloud (2.8 GB each): six ran out of memory. Its log says where it hit something ("hit 16.1 ... at 4647 m").
- Results of 2026-12-31 on the packs of builder 13: 24 driven whole, two in parts: Nara (narrow road: the test driver catches on
  a wall's end at 8,390 m and on a bridge at 10,902 m; the rest was driven from checkpoints 29 and 38) and Penz (the route turns back on itself within 6 m at 4,080 m, too tight for it).
  Also hit, and passed: 109 at 4,655 m (a house corner over the right half of the lane), 107 at 366 m, 003 at 288 m, 002 at 6 m and 3,769 m.
  003 at 288 m stops a test car that follows the line at 74 km/h (stuck beside the road); at 50 and 65 km/h it gets through.
  109 at 4,655 m and 003 at 288 m are not map faults (checked by the Lugano thread): narrow village streets (3.8 m and 2.8-3 m) between real houses,
  whose fronts stand 1 to 1.5 m from the middle. Leave the houses; the car has to go slowly on the middle line. The other places are not checked.
- `Engine.time_scale = 0` for a picture gives a step of 0 s and NaN in the car's sound: pause the tree instead (tests/race_look.gd).
- A pack whose textures are missing ("Can't load dependency res://common/textures") means that `textures_0.pck` is older than the zone: fetch it again.
- Found by the race test's pause (`--pause=1`): a car frozen by the menu had lost its speed when the menu closed. The game now gives it back (`Game._hold`).
