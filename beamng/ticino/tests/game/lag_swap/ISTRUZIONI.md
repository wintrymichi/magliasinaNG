# Ticino terrain swap diagnosis on DESKTOP-OUPOLOA (phase 0, 2026-12-21)

Thread "Studiare la patch dell'eseguibile per il Ticino fluido". Reply to michi in Italian. Same rules and setup as
`../lag_ab/ISTRUZIONI.md` (no BeamNG process running first: if one runs, STOP and report; audio master volume 0 and
controller vibration off, restored at the end; `fpsLimitBackgroundEnabled` off for the runs, settings.json restored;
no 30 fps cap: we measure frame times; `"diagnostics": true` in settings\ticino.json for the runs, michi's file back at
the end). Read docs/lezioni/test_nel_gioco_pc.md first.

Branch `ticino`, the installed Ticino on ticino-all-cdae (check a zone zip for .cdae files and note the base's date).
The mod's own Lua is used as installed: do NOT copy stream.lua into the user folder for this test (only the test
extension below). Use this folder's `ticinotest.lua` (it is the lag_ab one plus a "stand" phase).

## What is measured

What a terrain window swap costs, part by part, the camera standing still at the Manno spawn (`route_stand.json`):
after 150 s of settling the test does, 10 times each, 3 s apart: nothing (control), the same .ter again under a new
name (cells + GPU data of the block), the same base colour map again under a new name (the engine's repack of the
base map into temp/art/terrainMaterialCache), and both at once. out.txt gets one line per action and a summary
(`stand ter n=10: extra ms over 6 frames median ...`).

| run | cfg (copy to `<user>\ticino_stream_cfg.json`) | route (copy to `<user>\ticinotest\route.json`) | what |
|---|---|---|---|
| S1 | varianti/E_default.json | route_stand.json | the parts of a 1024 swap |
| S2 | varianti/G_finestra2048.json | route_stand.json | the same with a 2048 window (how each part scales) |
| V1, V2 | varianti/E_default.json | route_volo.json | the usual flight (Manno north, 33 m/s, 240 s), twice |
| V3, V4 | varianti/F_base_ferma.json | route_volo.json | the flight with the base colour map kept at moves (WRONG colours on purpose, only to measure) |

`<user>` = `C:\Users\michi\AppData\Local\BeamNG\BeamNG.drive\current`. One game start per run. About 50 min in all.
In V3/V4 beamng.log may show "Failed to create resource" for an old base map: expected, note how many.

## The executable (read only)

Before the first run copy `G:\SteamLibrary\steamapps\common\BeamNG.drive\Bin64\BeamNG.drive.x64.exe` (only a copy,
never change the original) to `C:\Users\michi\Desktop\exe_scan\BeamNG.drive.x64.exe` and write its size, sha256 and
the game version (`BeamNG.drive.exe` file version or the first lines of beamng.log) to
`C:\Users\michi\Desktop\exe_scan\info.txt`. The cloud thread reads it from there to check whether BeamNG.Earth's
Windows engine patches (terfast, dtsmooth) find their functions in 0.41.0. The copy is deleted when the thread says so.
It must NOT be uploaded anywhere (GitHub included): it is BeamNG's file.

## Report (to the thread)

Per run: S1/S2 the four summary lines of out.txt and the `stand: ... terrain materials ...` line; V1-V4 (second run of
each pair counts) mean fps, frames over 50 / 100 ms (ticino_frames.csv), the move rows of ticino_perf.csv (applyMs,
terMs, postMs, next1Ms-next4Ms, worstFrameMs). Save each run's out.txt, beamng.log, ticino_frames.csv,
ticino_perf.csv into `<user>\..\ticino_swap_results\<run>\` and zip them to `C:\Users\michi\Desktop\ticino_swap_results.zip`
(under 20 MB).

## Clean-up (always, also after an error)

The test extension / mod folder and mods\db.json restored, `<user>\ticino_stream_cfg.json`, `<user>\ticinotest\`,
the csv files, settings\ticino.json and settings.json restored, nothing left in `<user>\temp\ticino\` named
`*_stand*` (the test removes them itself). Leave the installed Ticino and the game as they were.
