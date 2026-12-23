# Reel "four towns from above": the camera flights (2026-12-23)

Films Mendrisio, Lugano, Bellinzona and Locarno with the free camera (no car views) for michi's reel. Script and scenes:
<https://claude.ai/artifact/NTvaZnGe3EiMvgXuVptiHe>. Not run in the game yet.

- Needs the NEW zones `ti_1_m2` (Mendrisio), `ti_1_0` (Lugano), `ti_1_3` (Bellinzona), `ti_m1_2` (Locarno), with the
  steps `lugano`, `stazioni_ticino` and `luoghi`. The October zones are not to be filmed.
- The rules of `../pari/ISTRUZIONI.md` hold: no BeamNG already running, audio and vibration off and restored at the
  end, everything copied to the user folder removed afterwards.

## Steps

1. Copy `lua/` and `scripts/` to `<user>\mods\unpacked\mngreel\`, `cfg.json` to `<user>\mngreel\cfg.json`.
2. `<user>\settings\ticino.json`: save it, then `"preset": "aerial"` (view 80 km, far trees and houses in detail).
3. SCOUT: `"mode": "frames"`, `"fps": 0.4` gives 2 to 5 pictures a shot in `<user>\screenshots\mngreel\<id>\`. Look at every
   one: only the stations, the castles and the Lugano places come from the pipeline's data, the other points (town centre and
   A2 of Mendrisio, Piazza Grande, the heights) are estimates. Correct `cfg.json` here in the repo.
4. RECORD: `"mode": "live"` with a vertical window (1440x2560 or 1080x1920) on the virtual display and a recorder at 60 fps;
   `out.txt` gives the start and end of each shot. If the flight stutters, `"mode": "frames"`, `"fps": 30` instead: smooth
   whatever the frame rate, but water and clouds move too fast.
5. Restore `ticino.json`, remove `mods\unpacked\mngreel`, `mngreel\` and `screenshots\mngreel\` once copied.
