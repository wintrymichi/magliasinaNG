# MagliasinaNG vs BeamNG.Earth: comparison shots on the main PC

For the Remote Control session on the main Windows PC (2026-12-22, thread "Confrontare Malcantone e BeamNG.Earth per
Reddit"). Pictures and a split-screen video of the same 13 camera shots in both maps, for michi's Reddit post.
Nothing is published from here.

## Rules (michi)

- Start only when the coordinator says the PC is free. If BeamNG is running, michi may be playing: ask, never close it.
- Never copy anything into `mods` while the game is open. Audio 0 and 30 fps during the runs (uncapped only in the 8 s measuring passes) (mngcmp.lua does it and
  restores it). At the end: Earth removed, test files removed, `mods/db.json` as before.
- Downloading and running the BeamNG.Earth app needs michi's yes written in this thread (the permission check asks for it).

## Files

`kit.ps1`, `mngcmp.lua`, `plan.json` from branch `claude/project-thread-oxkxvx`, folder
`beamng/verifica/confronto_earth`, into `%USERPROFILE%\Desktop\claude code\mngcmp_kit`. raw.githubusercontent.com is
blocked on this PC; the API works:

```
$b = "claude/project-thread-oxkxvx"; $d = "$env:USERPROFILE\Desktop\claude code\mngcmp_kit"; mkdir $d -Force
foreach ($f in "kit.ps1","mngcmp.lua","plan.json") {
  curl.exe -L --fail -H "Accept: application/vnd.github.raw" -o "$d\$f" `
    "https://api.github.com/repos/wintrymichi/magliasinaNG/contents/beamng/verifica/confronto_earth/$f`?ref=$b" }
```

## Steps (PowerShell in that folder, `-ExecutionPolicy Bypass`)

1. `.\kit.ps1 prep`: game closed, backs up `mods\db.json`, installs the extension and the plan. It prints which
   magliaso mods are active: it must be the v3.5 nightly (magliaso_pura_v3.5_nightly.zip). It also writes the
   hardware to D:\mngcmp_backup\hardware.txt; note the game's resolution and graphics preset for the video.
2. Scout: `.\kit.ps1 ours -NoFrames` (stills only, ~15 min). Send the 13 stills (`<user>\mngcmp\out\malcantone\*\still.png`)
   to the thread so the framings can be checked before the long runs.
3. `.\kit.ps1 ours` (stills + 3,120 video frames, ~40-60 min). The game quits by itself at the end.
4. `.\kit.ps1 earth-install`: downloads BeamNG.Earth 1.11.6 beta to `D:\mngcmp_earth` and presets its settings
   (Extreme, aerial photos, no HUD). Then `.\kit.ps1 earth`: the Earth app installs its mod, starts its server and the
   game, `--season off` (summer, as our map), cache on D:. Its console window must stay open; if it asks a question
   (game folder), the answer is `G:\SteamLibrary\steamapps\common\BeamNG.drive`. First run downloads data: allow
   ~1.5-2 h. If `log.txt` shows "NOT ready" on many shots, report it (do not shoot Earth half loaded).
5. `.\kit.ps1 encode`: one mp4 per shot (needs ffmpeg; without it zip the frames per shot) and the stills into
   `Desktop\claude code\mngcmp_results`. Move them to the cloud with the thread's folder tools.
6. `.\kit.ps1 earth-remove`, then `.\kit.ps1 clean`. Check: no `beamng_earth` in `mods\unpacked`, no `mngcmp.lua`,
   `D:\mngcmp_earth` gone, BeamNG closed, audio and fps settings as before.

## What mngcmp.lua does

Reads `<user>\mngcmp\plan.json` (make_plan.py: every camera point as lat/lon and as our level's x, y). In both maps:
the same ground measure under each point, 15 July 16:30 sun, no clouds, car hidden, no HUD, the game's graphics
settings untouched. On Earth it teleports to each shot and waits until BeamNG.Earth reports the place loaded (its
own benchmark's rule) plus 20 s; on our map it waits for the streamer. Frames are taken one by one (camera, settle,
screenshot), 8 s at 30 fps per shot. Before the frames, a real-time pass of the same camera path (no capture, no fps
cap; one warm-up pass, one measured) writes fps.json; kit.ps1 samples the game's RAM, the Earth app's RAM (its process
tree without the game) and the GPU memory (nvidia-smi, minus the value before the game started) every 2 s into
mem.csv, tagged with the shot being measured (michi 2026-12-22: FPS, RAM and VRAM in the video). Log: `<user>\mngcmp\out\<map>\log.txt`.
