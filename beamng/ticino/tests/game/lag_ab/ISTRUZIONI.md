# Ticino lag A/B test on DESKTOP-OUPOLOA (2026-12-21)

michi gave this test a turn of 1-2 hours on the PC. Reply to michi in Italian. Rules (CLAUDE.md, docs/lezioni/test_nel_gioco_pc.md):
check that no BeamNG process runs first (michi also plays: if one runs, STOP and report, do not close it); game audio
master volume 0 and controller vibration off during the test, restored at the end; no 30 fps cap here (we MEASURE fps),
but turn off `fpsLimitBackgroundEnabled` for the runs and restore settings.json at the end. At the end remove every
file listed under "Clean-up" and restore everything.

## What is tested

Branch `ticino` commit 9cc4f93 (or later). Four variants of the streamer, each flown TWICE (compare the second, warm
run of each), same route: free camera 2 m above the ground from the Manno spawn straight north, 33 m/s, 240 s.

| variant | file (copy to `<user>\ticino_stream_cfg.json`) | what |
|---|---|---|
| A | varianti/A_prima.json | as before: window 2048, no GC pacing |
| B | varianti/B_finestra1024.json | terrain window 1024 (a quarter of the swap) |
| C | varianti/C_finestra1024_gc.json | B + Lua GC pacing (gcpace.lua) |
| D | varianti/D_finestra1024_gc_varianti.json | C + forest SHAPE_VARIANTS 4 (spellings only for big populations) |

`<user>` = `C:\Users\michi\AppData\Local\BeamNG\BeamNG.drive\current`.

## Setup

1. Old Ticino overrides: run `D:\ticino_tools\pulizia_override.ps1` first (it moves old user-folder overrides out).
2. Check the Ticino install (mods\ticino_base_1..4.zip, server or zone packs) and note which base it is
   (`ticino_base.sha256` of release ticino-all-cdae is base b6348de). If Ticino is not installed, stop and report.
3. Copy `beamng/ticino/mod/lua/ge/extensions/ticino/*.lua` of the branch to `<user>\lua\ge\extensions\ticino\` (they override the mod's Lua in the base zip).
4. New helper: `gh release download ticino-all -R wintrymichi/magliasinaNG -p helper_ticino.zip` (draft release,
   built 2026-12-21 09:11Z) and use its exe instead of the installed one for the runs (it builds the window size the
   game asks for; the old one only 2048, which variant B-D would then build in Lua: still works, but note it).
5. Settings `<user>\settings\ticino.json`: keep michi's, add `"diagnostics": true` for the runs (writes
   ticino_frames.csv and ticino_perf.csv), put michi's file back at the end.
6. The flight: `ticinotest.lua` + `route.json` of this folder go to `<user>\ticinotest\` (route) and the extension
   must run from the main menu (it calls startFreeroamByName itself). Use the way the previous flights of
   2026-10-30/11-01 used if its files are still on the PC (D:\ticino_tools); otherwise a mod folder
   `<user>\mods\unpacked\ticinotest\` with `lua\ge\extensions\ticinotest.lua` and
   `scripts\ticinotest\modScript.lua` containing `load('ticinotest')` (save mods\db.json before, restore after).
   Start `Bin64\BeamNG.drive.x64.exe` from the game folder, with the helper (Start Ticino way: helper --game-pid).
7. Each run: wait for `DONE` in `<user>\ticinotest\out.txt`, close the game, save into
   `<user>\..\ticino_lag_results\<variant>_<run>\`: out.txt, beamng.log, ticino_frames.csv, ticino_perf.csv. Delete
   the csv files before the next run.

## Report (to the thread)

Per variant (second run): mean fps, frames over 50 / 100 / 200 ms (ticino_frames.csv), the window moves of
ticino_perf.csv (kind move: applyMs, terMs, postMs, worstFrameMs), and from beamng.log the `counts:` lines (gc full /
paced) and every `slow frame` line (what the streamer did). Pack the 8 result folders in one zip under 20 MB and put
it where the thread can read it (Desktop\claude code\ticino_lag_results.zip), then say so.

## Clean-up (always, also after an error)

- `<user>\lua\ge\extensions\ticino\` (the copied Lua), `<user>\ticino_stream_cfg.json`, `<user>\ticinotest\`,
  the test mod folder and mods\db.json restored, ticino_frames.csv / ticino_perf.csv, settings\ticino.json restored,
  settings.json restored (audio, vibration, background fps limit), the helper exe of the test if it was put elsewhere.
- Leave the installed Ticino and the game as they were. Shut nothing down unless michi says so.

## Getting these files on the PC

The kit is on branch `ticino` in `beamng/ticino/tests/game/lag_ab/` and the Lua in
`beamng/ticino/mod/lua/ge/extensions/ticino/` (raw.githubusercontent.com is blocked on the PC; use
`gh api repos/wintrymichi/magliasinaNG/contents/<path>?ref=ticino --jq .content` and decode the base64, or
`gh api -H "Accept: application/vnd.github.raw" "repos/wintrymichi/magliasinaNG/contents/<path>?ref=ticino" > file`).

## Round 3 (2026-12-21 afternoon): the 50-100 ms frames and standing in a town

Branch `ticino` at the commit that added `stream.BURST_SPLIT` (or later). Same setup, same flight (route.json),
release ticino-all-cdae, copy the branch's Lua again (step 3). No helper change.

| variant | file | what |
|---|---|---|
| E | varianti/E_giro3_default.json | defaults, slow-frame lines from 45 ms |
| F | varianti/F_giro3_burst_diviso.json | E + each part of a burst (deletions, far drops, far houses, far trees, far ground, objects, forest) in a frame of its own |
| G | varianti/G_giro3_diviso_fermo60.json | F + 60 ms of objects a burst while standing (only the standing run differs) |

1. Flights: E and F twice each (compare the second runs), as in rounds 1-2.
2. Standing in Lugano at 30 fps (`fpsLimitEnabled` true, `fpsLimit` 30): `route_fermo.json` with "spawn" set to a
   spawn of zone ti_1_0 from levels/ticino/info.json (not the "ligiaun" one: it stands in a wall) and "points" two
   points 1 m apart at it; 180 s, once with E and once with G (second runs again, a fresh game each).
3. Report per run: mean fps, frames over 50 / 100 ms, and from beamng.log every `counts:` line: the part in brackets
   after "frames over 50 ms" counts those frames by what changed the scene in them (obj, del, col, forest, farGround,
   farTrees, farHouses, swap, none). Sum them over the run per tag. For the standing runs: "objects ... to make" over
   time (how fast the queue drains). Slow-frame lines from 45 ms: the 10 most common "streamer:" values.
4. Clean-up as above (also the 30 fps cap back off: restore settings.json).

## Round 4: fewer, bigger bursts while driving

Round 3 showed that a burst frame costs ~24 ms of Lua (1-3 objects) plus ~21 ms of RenderShadows (the static shadow
map redrawn), and in flight the long queue shortens the time between bursts to BURST_EVERY_SLOW_MS (200 ms): ~5 burst
frames a second. H and I give each burst 2x / 3x the budget (objects, deletions, far sets) at 2x / 3x the interval: the
same throughput (sim, 8 ms a shape, 90 s at 120 km/h: objects made A 3,985 / H 4,212 / I 4,233, far 1,354 / 1,463 /
1,466) in fewer scene-changing frames (frames over 10 ms of Lua 521 / 356 / 290), each one longer. Whether the shadow
redraw saved outweighs the longer frames is only measurable in the game.

| variant | file | what |
|---|---|---|
| E | varianti/E_giro3_default.json | defaults (reference) |
| H | varianti/H_giro4_burst_x2.json | bursts of 40 ms every >= 400 ms |
| I | varianti/I_giro4_burst_x3.json | bursts of 60 ms every >= 600 ms |

Flights only (route.json), each variant twice, compare the second runs. Report as in round 3, plus the total time of
frames over 50 ms (sum of their ms) and the 99th percentile frame time. Clean-up as above.
