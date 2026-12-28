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

## First analysis of real sessions (2026-12-29, no code changed)

- **Freezes at the first drive after every new Malcantone zip.** Hundreds of frames over 100 ms in the first minutes of the first
  game with a version, a handful in the later ones on the same PC. In beamng.log of such a game the TextureCooker imports 474 of
  our PNG textures to `temp/levels/magliaso_pura/*.dds` 100 to 240 s after the start, each followed by a "File changed" reload.
  The v3.6.3 zip holds 693 PNG and 24 DDS, and the launcher rightly clears that cache at each new zip (`ClearLevelCache`).
  Very likely cause, not yet proven by a before/after run (the imports alone add up to 30 s).
- The remedy is on the branch `ticino`: `beamng/pipeline/textures_dds.py`. Its MIN_PX of 512 would leave the small signs as
  PNG, and they are many: lower it for the Malcantone, and watch the zip's size (GitHub's 2 GiB a file).
- A test of a new zip on a PC that already played it hides these freezes: move `temp/levels/<level>` aside first.
- Traps in the records: `game_vram_gb` is read once at the start and is no peak (the adapter list takes over 3 ms, so
  `adapterPoll` goes off); `map_version` is `ticino-nightly` for every Ticino version; the Malcantone nightly always carries the
  date the pre-release was first published; the game caps a frame's dtRaw at 1000 ms, so longer freezes count as 1 s;
  `cpu_ms` may hold waiting time when vsync or a limiter is on. Compare versions only after these are fixed.
- Sessions of one PC can be grouped only by its parts (card, processor, RAM): a guess, never an identity.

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
