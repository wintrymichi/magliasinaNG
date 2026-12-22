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

## Time trials in BeamMP (magliaso_multiplayer, 2026-12-22)

- michi: "le cronoscalate sono disattivate con BeamMP". BeamMP has no code about missions at all: the cause is the game
  state. Once the map is loaded BeamMP's runPostJoin sets `core_gamestate.setGameState('multiplayer', 'beammp',
  'multiplayer')`, and the game (0.41) draws mission markers, opens the mission screen and lists missions on the big
  map only in the states of `gameplay_playmodeMarkers.validPlaymodeMarkersStates` = {freeroam, career}
  (isStateWithPlaymodeMarkers, used by markerInteraction, missionScreen, bigMapPoiProvider, minimap).
  `missionManager.allowMissionInteraction` also refuses non-freeroam states, but nothing calls it (commented out).
  Read in the installed game's lua folder on the main PC (folder tools, read only) and in github.com/BeamMP/BeamMP
  v4.23.2; a guess that "BeamMP turns missions off on purpose" would have sent the search into BeamMP's code.
- Fix: extension magliaso_multiplayer (beamng/mod), in a BeamMP session on magliaso_pura and every magliasina_* race level
  only: adds "multiplayer" to validPlaymodeMarkersStates and, because a mission that ends sets the state back to
  freeroam/freeroam (missionManager taskStopFadeStep), gives BeamMP its state back the frame after (else BeamMP's
  chat/players layout would be gone). Tests: beamng/mod/tests/test_multiplayer_lua.py (LuaJIT via lupa).
- A mod that is not on the server is switched off by BeamMP when the session's mods load (MPModManager): the fix
  works only inside the map zip or as a zip in the server's Resources/Client. A player's own overlay zip in mods is
  not a way to test it online. The updater moves only magliaso_pura*.zip, so a server zip needs another name.
- Not yet seen in the game (2026-12-22): whether a time trial in BeamMP has other problems (the mission's vehicle
  swap, pausing, other players' cars on the route).
- The first version knew only magliasina_cronoscalata; launcher 1.9 gives every race its own level
  (magliasina_crono_*, magliasina_rally_*). Match level folders by the magliasina_ prefix, not by a list of names.
  The zip put on the server on 2026-12-22 19:03Z is that first version.
