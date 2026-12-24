# In-game test of v3.6 with one ground, on the main Windows PC

For the Remote Control session of the thread "Sistemare le scarpate una volta per tutte" (2026-12-24). michi, 10:13Z: "ok
quando il malcantone ha finito le scarpate provalo sul pc". Reply to michi in Italian. Nothing is published from here.

## What changed in the map (what to look for)

v3.5 had two grounds one over the other near the roads: the terrain and a mesh over it (the "skin"), with pale patches, dark
strips and holes where they did not meet, black meadows beside the woods, humps in the asphalt after Pura, pavements standing up
as triangles between two roads. The test zip has the terrain only (one zip, no `_skin.zip`), the roads levelled, the pavements
at the height of their road.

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
`beamng/verifica/scarpate_v36`, into `%USERPROFILE%\Desktop\claude code\scarpate_v36_kit` (raw.githubusercontent.com is blocked on
this PC, the API works):

```
$b = "claude/project-thread-nckf4z"; $d = "$env:USERPROFILE\Desktop\claude code\scarpate_v36_kit"; mkdir $d -Force
foreach ($f in "kit.ps1","mngscarpate.lua","plan.json","ISTRUZIONI.md") {
  gh api -H "Accept: application/vnd.github.raw" "repos/wintrymichi/magliasinaNG/contents/beamng/verifica/scarpate_v36/$f`?ref=$b" |
    Out-File -Encoding utf8 "$d\$f" }
```

(or `curl.exe -H "Accept: application/vnd.github.raw" -o ...` as in earlier kits; a byte order mark in the .json is read.)

## Steps (PowerShell in that folder, `-ExecutionPolicy Bypass`)

1. `.\kit.ps1 prep` (read what it prints: which versions are on, files of the level in the user folder), `.\kit.ps1 wait` until the
   test zip is on the draft release (the build on GitHub ends about 12:25 UTC; in the background, or again if it runs out), then
   `.\kit.ps1 get`. The kit was written without a PowerShell to try it: read a step before running it, and mend what is wrong.
2. `.\kit.ps1 use new` (the test zip goes into `mods` under its own name, `magliaso_pura_scarpate_test.zip`: today's public
   nightly has the same file name as the test zip and must stay as it is), `.\kit.ps1 run nuovo` (about 20 min: 31 pictures, 240 points of the ground, 150 s of driving). Check in the
   printed mods that only the test zip of the Malcantone was on, and that the level loaded without missing files (`beamng.log`: lines
   with "Failed to load", "missing", NO-MATERIAL).
3. LOOK at the pictures (`<user>\mngscarpate\out\nuovo\*.jpg`), all of them: `s1`-`s6` are the places of michi's six
   screenshots. Write for each what one sees: patches of another ground, dark or black ground, holes (sky or nothing under a
   bank), a strip between road and bank, floating or sunk things (trees, posts, walls), humps in the asphalt, triangles. Be
   strict: a defect found now is what this test is for.
4. `ground.csv`: collision, drawn surface and terrain must agree (count the points where they differ by more than 0.15 m and give the
   worst). `drive.csv`: did the car keep to the road, any jump (vz)?
5. Only if the thread says that the measuring may start: `.\kit.ps1 run nuovo_volo -OnlyFlight`, then `.\kit.ps1 use old`,
   `.\kit.ps1 run v35 -Flight`. The second pass of each flight counts.
6. `.\kit.ps1 results`, then `.\kit.ps1 clean`. Files leave the PC only with michi's written yes in the thread.
