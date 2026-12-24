# In-game test of the tyres (wheel_ramps, issue #15), on the main Windows PC

For the Remote Control session of the thread "Risolvere le gomme bucate per sempre" (2026-12-24). Reply to michi in Italian. Nothing is
published from here.

**Not before michi says that the PC is free** (2026-12-24: "Intanto non usare il pc per beamNG ci sto giocando") **and the test of
`scarpate_v36` is over and cleaned.** The test zip must be one that was built with the step `wheel_ramps`.

## What it does

An ETK 800 is thrown sideways (50 degrees) over 36 vertical edges of 5-34 cm next to the roads, at 50 and 80 km/h, first with the
invisible ramps and then, in the same start of the game, with the ramps taken out. After each throw the car says how many tyres
are flat. The places (`plan.json`, `make_plan.py`) have no wall, tree, roof or steep ground on 17 m of track.

## Rules

Those of `../scarpate_v36/ISTRUZIONI.md`: never close a running game, never copy into `mods` while it runs, audio 0, 30 fps,
vibration off, the Ticino's files stay as they are, `clean` at the end, files leave the PC only with michi's written yes. The kit was
written without a PowerShell to try it: read a step before running it.

## Steps (folder with `kit.ps1`, `mnggomme.lua`, `plan.json`)

1. `.\kit.ps1 prep`, `.\kit.ps1 wait`, `.\kit.ps1 get`, `.\kit.ps1 use new`.
2. `.\kit.ps1 run gomme` (about 30 min). `log.txt` ends with two lines "ramps: 72 throws, n with a flat tyre" and "none: ...", and
   "ramps taken out" must be about 250.
3. `throws.csv`: `down_to_ground` is the height just before the edge and must be larger in the lines `none` (else the ramps
   were not there, or were not taken out, and the test says nothing); `speed_at_edge` -1 = the car did not reach the edge (does
   not count); `deflated0` must be 0. Compare `deflated` of the same place and speed.
4. `.\kit.ps1 results`, `.\kit.ps1 clean`.
