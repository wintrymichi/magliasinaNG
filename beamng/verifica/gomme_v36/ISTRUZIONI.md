# In-game test of the tyres (wheel_ramps, issue #15), on the main Windows PC

For the Remote Control session of the thread "Risolvere le gomme bucate per sempre" (2026-12-24). Reply to michi in Italian. Nothing is
published from here.

The PC is shared: only when the game is closed and it is this thread's turn (2026-12-24 13:13Z: the slopes thread said the PC is
free; michi's go for the PC 12:43Z). The level is the slopes thread's test zip `D:\scarpate_test\magliaso_pura_v3.6_nightly.zip`, read and
copied, never moved; the ramps round the test places come from `ramps.zip` (`make_pack.py`) as loose files in the user folder.

## What it does

An ETK 800 is thrown sideways (50 degrees) over 32 vertical edges of 5-45 cm next to the roads, at 50 and 80 km/h, first with the
invisible ramps and then, in the same start of the game, with the ramps taken out. After each throw the car says how many tyres
are flat. The places (`plan.json`, `make_plan.py`) have no wall, tree, roof or steep ground from 11 m before to 9 m after the edge.

## Rules

Those of `../scarpate_v36/ISTRUZIONI.md`: never close a running game, never copy into `mods` while it runs, audio 0, 30 fps,
vibration off, the Ticino's files stay as they are, `clean` at the end, files leave the PC only with michi's written yes. The kit was
written without a PowerShell to try it: read a step before running it.

## Steps (folder with `kit.ps1`, `mnggomme.lua`, `plan.json`)

1. `.\kit.ps1 prep`, `.\kit.ps1 get`, `.\kit.ps1 use new`.
2. `.\kit.ps1 run gomme` (about 30 min). `log.txt` ends with two lines "ramps: n good throws, m with a flat tyre" and "none: ...", and
   "ramps taken out" must be 29 (all of the pack).
3. `throws.csv`: `down_to_ground` is the height just before the edge and must be larger in the lines `none` (else the ramps
   were not there, or were not taken out, and the test says nothing); `drift_before` a few cm, `game_speed` 1; `speed_at_edge` -1 = the car did not reach the edge (does
   not count); `deflated0` must be 0. Compare `deflated` of the same place and speed.
4. `.\kit.ps1 results`, `.\kit.ps1 clean`.

## The six tests (`-Test`, default `noburst`; the same value for every step of the kit)

- `edges` (first): with and without the ramps, 32 places. `where` (second): where the first tyre goes flat, and flat asphalt.
- `steps` (third, about 10 min; michi wants the PC tests short): on the flat road place f1 a smooth test floor 15 cm over the road with one step, 12 of them (0-12 cm,
  3-90 degrees), 4 throws each. Look at the log after the first step: "s00_90: floor 0.000, after the step 0.000"; an error there means that
  the floor did not come up and the run ends at once. No throw over `s00_90` may flatten a tyre (else the floor itself is wrong).
- `again` (fourth, about 15 min): 18 places, 50 degrees, 50 and 80 km/h, with the ramps of 12 degrees and then without. The log says
  "ramps in the level" and later "ramps taken out", both the number `ramps` of again/plan.json.
- `layers` (fifth, about 6 min of game): a 10 cm step on the test floor built in seven ways, one surface or several sheets; `v10` must
  flatten tyres, `one12` must not.
- `noburst` (sixth, `use installed`): the mod's magliaso_gomme as a small mod of its own over the installed map, 16 throws, no tyre may go flat.
- Never pipe a step of the kit into `Select-Object -First`: PowerShell stops the script at that line, half done.
- `run` can end with code 255 although all went well (cause not found): `done.txt` counts.
