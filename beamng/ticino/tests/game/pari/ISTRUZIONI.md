# "Pari" bench: Ticino against the Malcantone on the main PC (2026-12-22)

Goal (michi, 2026-12-22): Ticino must run as well as the Malcantone. This kit measures both THE SAME WAY, so every
Ticino change can be compared with the bar. Reply to michi in Italian. Rules (CLAUDE.md, docs/lezioni/test_nel_gioco_pc.md):

- First check that no BeamNG process runs. michi may be playing: if one runs, STOP and report, do not close it.
- Game audio master volume 0 and controller vibration off during the runs; restore at the end.
- We MEASURE fps: no 30 fps cap, and `fpsLimitBackgroundEnabled` false for the runs (the window is not always focused).
  Save settings.json first and put it back at the end. Same graphics preset as michi uses; write it in the report.
- Never copy zips into mods while the game runs.

`<user>` = `C:\Users\michi\AppData\Local\BeamNG\BeamNG.drive\current`, game = `G:\SteamLibrary\steamapps\common\BeamNG.drive`.

## Setup

1. Check what is installed: mods\db.json, the Malcantone zips (v3.5 = magliaso_pura_v3.5.zip + _skin.zip, active) and
   Ticino (ticino_base_1..4.zip + zones, through mods\ticino_d / ticino_zones junctions; base sha in
   ticino_base.sha256 = release ticino-nightly). Note it. Both must be ACTIVE for their runs (BeamNG loads only the
   level asked for, so both can stay active). If Ticino is missing, report and run only the Malcantone.
2. Old Ticino overrides: if `D:\ticino_tools\pulizia_override.ps1` exists, run it. `<user>\lua\ge\extensions\ticino\`
   must NOT exist (no Lua overrides) unless the round says to copy some.
3. Test mod: copy `lua\` and `scripts\` of this folder to `<user>\mods\unpacked\mngpari\` (save mods\db.json first).
4. The Ticino streaming helper: start Ticino the way the installer's shortcut does (helper with --game-pid), or the
   streamer builds the terrain window in Lua (slower). Write which way was used.

## Runs

For each config in `cfg\` (order: malcantone_ai, ticino_lugano_ai, ticino_manno_ai, ticino_volo):

1. Copy it to `<user>\mngpari\cfg.json` (delete old `<user>\mngpari\*.csv/*.txt` of the same label first).
2. Start `mem_sampler.ps1 -Out <user>\mngpari\<label>_mem.csv` in the background, then the game:
   `Bin64\BeamNG.drive.x64.exe` from the game folder (plus the Ticino helper for Ticino runs). The extension starts the
   level by itself from the main menu, waits until it is ready, runs, writes `DONE` in `<user>\mngpari\out.txt`.
3. After DONE: close the game, keep `<user>\mngpari\` files and `<user>\beamng.log` as `<label>_beamng.log`.

## Report

One line per run from `<label>_summary.txt` (mean fps, median, 1 % low, frames over 50/100/200 ms, time in frames over
50 ms), the peak of private / working set / GPU memory from `<label>_mem.csv`, the load time (out.txt "loaded after"),
and for Ticino every `slow frame` / `counts:` line count from the log. Pack all result files (no zips of the map) in ONE
zip under 20 MB: `Desktop\claude code\pari_<round>.zip`, and say so in the thread.

## Clean-up (always, also after an error)

`<user>\mods\unpacked\mngpari\`, mods\db.json restored, `<user>\mngpari\` (after the results are packed), settings.json
restored (audio, vibration, background fps limit), any copied Lua override removed. Leave both maps installed and
active as they were.

## Lessons of round r0 (2026-12-22) and the runs to use from r1 on

- `load('mngpari')` in a modScript never starts the extension: `extensions.load`. `ai.setMode("random")` never drives on
  either level, and Ticino has no AI map (`"aiMap"` is off by default in settings/ticino.json): compare FLIGHTS.
- The window in the background is capped (41-50 fps, driver or Windows): the game must be the FOREGROUND window for a
  fps measure. Load time: from beamng.log ("Level loaded in"), the test's own clock stands still while loading.
- `malcantone_pari` and `ticino_pari` fly the SAME real route (Manno, Agno, Magliaso, the two levels share the
  coordinates) at 33 m/s: that pair is the comparison. `ticino_lugano_volo` = the town, 20 m/s. Fly each twice in a row
  in fresh games and use the second.
