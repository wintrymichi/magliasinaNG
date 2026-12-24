# In-game test of v3.6 with one ground, on the main Windows PC

For the Remote Control session of the thread "Sistemare le scarpate una volta per tutte" (2026-12-24). michi, 10:13Z: "ok
quando il malcantone ha finito le scarpate provalo sul pc". Reply to michi in Italian. Nothing is published from here.

## What changed in the map (what to look for)

v3.5 had two grounds one over the other near the roads: the terrain and a mesh over it (the "skin"), with pale patches, dark
strips and holes where they did not meet, black meadows beside the woods, humps in the asphalt after Pura, pavements standing up
as triangles between two roads. The test zip has the terrain only (one zip, no `_skin.zip`), the roads levelled, the pavements
at the height of their road.

First test (2026-12-24, noon): the six places of michi's screenshots were right; left were stretched textures on the steepest
banks, teeth of ground beside the road, a pavement drawn as a column. The second zip has these mended, and also: the road
lines laid again as smooth curves, the guard rails in one line, the cross of Bedigliora at the right junction and the rally stage
Novaggio - Breno - Aranno.

## Rules (michi)

- If BeamNG is running, michi may be playing: stop and ask, never close it. Never copy into `mods` while it runs (every step of
  the kit checks).
- Audio 0 and 30 fps (the script does it and puts it back; only the flights run without the cap); controller vibration off for
  the drive if `prep` shows such a key in the settings. Pictures only after the textures loaded (the script waits).
- Never delete or move anything of the Ticino (`G:\ticino_*`, `mods\ticino_d`, `mods\ticino_zones`): it stays off. In the
  launcher do not press "Controlla e ripara i file".
- If the PC's own permission check refuses a step, stop there and tell the thread what it was: michi decides. No way around it.
- At the end everything as before (`clean`), and say so.

## Files

`kit.ps1`, `mngscarpate.lua`, `plan.json`, this file: branch `claude/project-thread-nckf4z`, folder
`beamng/verifica/scarpate_v36`, into `%USERPROFILE%\Desktop\claude code\scarpate_v36_kit`, over the older ones
(raw.githubusercontent.com is blocked on this PC, the API works):

```
$b = "claude/project-thread-nckf4z"; $d = "$env:USERPROFILE\Desktop\claude code\scarpate_v36_kit"; mkdir $d -Force
foreach ($f in "kit.ps1","mngscarpate.lua","plan.json","ISTRUZIONI.md") {
  $t = gh api "repos/wintrymichi/magliasinaNG/contents/beamng/verifica/scarpate_v36/$f`?ref=$b" --jq .content
  [IO.File]::WriteAllBytes("$d\$f", [Convert]::FromBase64String($t -join "")) }
```

(Byte by byte: `Out-File -Encoding utf8` of PowerShell 5.1 puts a BOM in front, and the game's JSON and Lua readers stumble over it.)

## Steps (PowerShell in that folder, `-ExecutionPolicy Bypass`)

The kit works in `D:\scarpate_test2`; `D:\scarpate_test` (the first zip) belongs to the test of the tyres too: leave it.

1. `.\kit.ps1 prep` (which versions are on; it stops if files of the level lie in the user folder), then
   `.\kit.ps1 get -Sha <the sha256 the thread gives>`.
2. `.\kit.ps1 use new`, `.\kit.ps1 run nuovo -Flight` (about 45 min: 55 pictures, 240 points of the ground, the AI from Magliaso to
   Pura, two flights of 3.5 min flown twice; the flights measure and need the game in front: nothing else on the PC meanwhile, and
   only after the thread says that the measuring may start, else without `-Flight`). Check in the printed mods that only the
   test zip of the Malcantone was on, and that the level loaded without missing files (`beamng.log`: "Failed to load",
   "missing", NO-MATERIAL).
   `-Bus` (only with a zip that has the bus, the sixth build and later) adds four pictures of the yellow bus of the mod, `bus_right`,
   `bus_left`, `bus_back`, `bus_front`: the signs must read FUORI SERVIZIO and the plate TI 562804, nothing orange ("no texture"),
   and `beamng.log` must have no error with `mng_pastaauto` or `mngPastaAutoSign` (the kit prints these lines).
   `-Short` (michi, 14:40Z: the tests were far too long) takes the list `short` of plan.json and one of the two flights. In the session
   with the first zip that was 16 pictures and the drive from Pura on (13 minutes with `-Bus -Flight`). For the check of the
   last zip it is 7 pictures and a drive of 700 m over the two repaired places after Pura: `run finale -Short`, about 6 minutes.
3. `.\kit.ps1 use old`, `.\kit.ps1 run v35 -Flight -NoPhotos` (about 25 min): the same drive and flights on v3.5. The thread can ask
   for this one first, while the zip is still being built. `use` empties the level's cache of the test, so both start alike.
4. LOOK at the pictures (`<user>\mngscarpate\out\nuovo\*.jpg`), all of them. `s1`-`s6` are the places of michi's six screenshots, `c1`-`c4`
   steep banks from close by (the moss must not be stretched, no hard border between two pieces, no relief turned inside out),
   `r1`, `r2` guard rails, `x1`, `x2` the cross of Bedigliora, `m1`, `m2`, `l1`, `l2` road lines, `e1`-`e3` the edge of the asphalt, `t1`, `t2` the triangles and the hole in the road after Pura (gone from the seventh build on), `p5` the
   start of the rally stage. Write for each what one
   sees: patches of another ground, dark or black ground, holes (sky or nothing under a bank), a strip between road and bank,
   floating or sunk things (trees, posts, walls), humps in the asphalt, triangles. Be strict: a defect found now is what this
   test is for.
5. From `log.txt` of both runs: the lines "ground", "drive", "bumps" with their places, "flight ... pass 2" (the first pass warms up), the
   most of RAM and VRAM, the time to load. `ground.csv`: collision, drawn surface and terrain must agree (count the points
   where they differ by more than 0.15 m and give the worst).
6. `.\kit.ps1 results`, then `.\kit.ps1 clean`: everything as before, and v3.5 on again with the launcher's two small mods. Say so.
   The pictures of this test may leave the PC (michi, 12:41Z: "sì porta fuori dal pc le foto della prova"); logs and
   measures stay, the thread needs only their numbers.
