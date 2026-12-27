# Reel "four towns from above": the camera flights (2026-12-23)

Films Mendrisio, Lugano, Bellinzona and Locarno with the free camera (no car views) for michi's reel. Script and scenes:
<https://claude.ai/artifact/NTvaZnGe3EiMvgXuVptiHe>. Scouted in the game on 2026-12-24.

- Needs the NEW zones `ti_1_m2` (Mendrisio), `ti_1_0` (Lugano), `ti_1_3` (Bellinzona), `ti_m1_2` (Locarno), with the
  steps `lugano`, `stazioni_ticino` and `luoghi`. The October zones are not to be filmed.
- The rules of `../pari/ISTRUZIONI.md` hold: no BeamNG already running, audio and vibration off and restored at the
  end, everything copied to the user folder removed afterwards.

## Steps

0. In `cfg.json` write the mounted zones in `"zones"`: the shots that need another one are left out by themselves
   (`LEFT OUT` in `out.txt`). `"only": ["id", ...]` films just those.
1. Copy `lua/` and `scripts/` to `<user>\mods\unpacked\mngreel\`, `cfg.json` and `drives.json` to `<user>\mngreel\`.
   The game stays at its own 2560x1440; the vertical picture is the middle of it, so only the middle 32 % of the width
   counts when looking at a framing.
2. `<user>\settings\ticino.json`: save it, then `"preset": "aerial"` (view 80 km, far trees and houses in detail).
3. SCOUT, about 45 min: `"scout": true`. Three pictures a shot in `<user>\screenshots\mngreel\<id>\`. Look at every one:
   nothing under the ground, no hole beyond the installed zones, no car in the flights, nothing half loaded. Only the
   stations, the castles, the A2 and the Lugano places come from the pipeline's data; the other points are estimates.
   One sheet to look at: ffmpeg does not glob on Windows, so list the files in `list.txt`
   (`file 'path'` lines, in the order of `cfg.json`) and `ffmpeg -f concat -safe 0 -i list.txt -vf "scale=270:-1,tile=9x8" -frames:v 1
   -update 1 sheet.jpg`.
   Correct `cfg.json` here in the repo and scout only the shots that changed.
4. FILM, about 50 min and more if saving is slow: `"scout": false`. 30 pictures a second of film, 3,750 in all, whatever
   the frame rate. `<user>\mngreel\out.txt` follows it and ends with `DONE`; a line `MISSING` is a picture not saved.
5. One film a shot, all small enough to carry away:
   `ffmpeg -framerate 30 -i <id>\%05d.jpg -vf crop=810:1440 -c:v libx264 -preset slow -crf 16 -maxrate 18M -bufsize 18M -pix_fmt yuv420p <id>.mp4`
6. Restore `settings.json` (audio, vibration) and `ticino.json`, remove `mods\unpacked\mngreel`, `mngreel\` and `screenshots\mngreel\` once
   the films are safe elsewhere.

Cut: `/mnt/project-files/reel_quattro_citta/script/render.py <folder of films> out.mp4` (voice, subtitles, signs, end card;
a missing shot becomes a grey card with its name).

## The seconds of driving

michi records them when at home (one minute a town); otherwise the `guida_*` shots do it: an ETK 800 follows
`drives.json` by itself, 45 km/h at most, once seen from outside and once from the driver's seat. Lugano: the lake road to
the LAC; Bellinzona: the north foot of Castelgrande; Locarno: the lake side.

- `drives.json` is made from the AI roads of the v3.6 zones (2026-12-23). If the zones are built again: `python3 make_drive.py <level>/main/MissionGroup/AIRoads/items.level.json drives.json` (needs scipy).
- The pictures have no sound: the cut takes the engine from michi's own recording of 2026-12-22, the game stays silent.
- scriptai keeps to the times of the points: after a hang it races to catch up. Watch the recording for that and for lamps
  or walls in the lane.

## Lessons

- createScreenshot2 saves some frames after the call: the extension waits for each file before it moves the camera (as
  magliaso_reel.lua of the December reel did). The first version of this kit moved on after one frame.
- 2026-12-23: the heights of the level are metres above sea level (lake of Lugano 271, of Locarno 193). The first cfg.json and
  the older reel plan of 2026-12-21 took 150 m off them (`z0` of `zones/ticino_plan.json` is the terrain block's own
  offset): the cameras would have been under the ground. Found by comparing with the AI roads' heights.
- Scout of 2026-12-24, first run in the game. `GFXDevice.setVideoMode` to 1080x1920 borderless did nothing (2560x1440
  pictures): the middle is cut out instead. Hour 0.80 is a dark violet dawn in this level: 0.15 now. Camera "driver" is
  "occupant.FL" (docs/lezioni/test_nel_gioco_pc.md already said so). The Bellinzona route began at a traffic island
  (11104, 22885) and the car got stuck on it: the AI roads do not know the islands, so the route starts after it. The dive on
  Locarno ended in the trees of the park. Grass grows through the asphalt of the A2 at Mendrisio (8178, -13715): shot removed.

# Reel "ho costruito il Ticino in un videogioco" (2026-12-27)

`cfg_vero.json` + `drives_vero.json` (copy it to the game as `mngreel\drives.json`): the views of five free photos and
the black Nissan (`cfg.car`, `cfg.carConfig`: a mod the player has). michi asked for the car here; other reels stay without.

- Pose and field of view of each photo were solved by least squares from 9-24 corners seen both in the photo and in the shapes of
  the public zones (overlay of the edges on the photo: 1-10 thousandths of the width off). The shot starts there, so its first
  picture lies on the photo.
- A landscape photo is compared with the middle 1620x1440 of the picture (half a screen), a portrait one with 810x1440.
- `shot.clear`: the photographers stood on the ground, the 6 m of `cfg.clear` would lift the camera away.
- `"camera": "follow"` / `"path"`: free camera on the car, or beside its road.
- 2026-12-27, michi: record the screen (`"mode": "live"`, OBS or ffmpeg ddagrab) instead of one picture after the other: an hour for 15 short
  films was too long. The pictures one by one stay for a PC that cannot hold the frame rate.
