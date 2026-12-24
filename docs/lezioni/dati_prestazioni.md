# Anonymous performance data

How the map runs on the players' PCs (michi, 2026-12-23): the launcher asks once, and after a yes sends one record per
session. Pieces: `beamng/launcher/Online/magliasinaPerf.lua` (measures in the game), `beamng/launcher/Core/Perf.cs` and
`MainWindow.Perf.cs` (question, mod, sending), `beamng/prestazioni/worker` (Cloudflare Worker, D1 database, overview
page at `/`), `.github/workflows/prestazioni_deploy.yml` (branches test, main deploys), `web/privacy.html`.

## Rules

- Anonymous means: no ID of the player or the PC, not even a random one that stays the same. Each record's number is
  used once. So "how many PCs" cannot be answered, only "how many sessions"; do not add an ID to answer it.
- The worker builds every stored record field by field (`clean()`): a new field must be added in the Lua or Perf.cs AND
  there, and in the text of the question (`perf.yes.list`) and of web/privacy.html. No line of beamng.log is ever sent (they
  hold `C:\Users\<name>`): only counts by kind, and file:line of our own scripts.
- Apart from the leaderboards on purpose (other worker, other database): those hold nicknames and hashed addresses.
- The records are for michi: do not commit them, the repository is public. michi downloads them from the page
  («Scarica per Claude») and gives the file to a thread.

## Facts read in the game's Lua (0.41, 2026-12-23)

- `onUpdate(dtReal, dtSim, dtRaw)`; the registry has `$fps::cpuTime`, `$fps::gpuTime` (-1 = not known), read by the game's
  own telemetry (`lua/ge/extensions/telemetry/`), a good place to look for what the engine can tell.
- `Engine.Platform.getMemoryInfo()`: `osPhysAvailable` is the RAM INSTALLED, not the free one; free = minus `osPhysUsed`.
  `getGPUAdaptersInfo()` has `localUsageBytes` (video memory used), `dedicatedVideoMemoryBytes`, `driverVersion`.
- The level is loaded between `onClientPreStartMission(path)` and `onWorldReadyState(2)`. Frames in the background
  (`Engine.isProgramFocused()`), paused (dtSim 0) and the first 10 s do not count.
- The file is written when loading starts, so that a crash while loading leaves a session with phase "loading".

## Not known yet

- The patterns of beamng.log for missing textures, missing shapes, a lost graphics card and memory (Perf.cs `Codes`) are
  guesses, except `[NO-MATERIAL]` and Lua errors, which were seen in real logs. Check them on the first real crashes.
- The measurement ran only in LuaJIT with a made-up engine (`Online/test_perf_lua.py`) until its first test in the game.

## Tests

- `wrangler dev` from the cloud container: works, also the rate limit binding (`[[ratelimits]]`, wrangler 4.36 or newer).
  Its dev.log lands in the worker folder and was committed once: it is in .gitignore now.
- `node test/sample.mjs http://127.0.0.1:8788 160` fills the local database with made-up sessions to look at the page.
- First deploy from main (run 51407438263, 2026-12-23): red although the worker was up. `curl | grep -q` under `pipefail`:
  grep stops at the first match, curl cannot write the rest and ends with 23. Save the page first, then grep the file.
