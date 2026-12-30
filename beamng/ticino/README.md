# Ticino for BeamNG.drive

The second map of this repository: all of Canton Ticino (87 zones of 7.7 x 7.7 km, about 62 x 93 km) in one
BeamNG level, `ticino`, streamed around the car. It is built by the same pipeline as the Malcantone map
(`beamng/pipeline`, level `magliaso_pura`) with the same detail: swissALTI3D terrain at 1.5 m, swissBUILDINGS3D
buildings, the survey's roads, walls, pavements, bridges, tunnels, motorways, forest, signs and traffic signals.
The two maps are separate mods and can be installed together: nothing here changes the Malcantone level.

Branch: `ticino`. Status: public pre-release **`ticino-v1`** (releases/tag/ticino-v1; the Malcantone v3.1.1 stays the
latest release). See "State" at the end for what is still open.

## Install (Windows)

Needs BeamNG.drive 0.40.x from Steam, about **52 GB** free on the disk of the BeamNG user folder for the mod and
about 15 GB more that the game fills with its cache of the level as you drive, 16 GB of RAM (32 GB recommended) and
a GPU with 8 GB of video memory or more.

1. Download `installer_ticino.zip` from the release [ticino-v1](https://github.com/wintrymichi/magliasinaNG/releases/tag/ticino-v1)
   and unpack it anywhere (or use the Ticino app, `TicinoServer.exe`, from the same release).
2. Close BeamNG and double-click **`Install Ticino.bat`**.

The installer (`install/install_ticino.ps1`):

- downloads the zips of the release (93 in November 2026: the base in four parts, `ticino_base_1.zip` with the scene,
  the streaming mod and the map, `_2` the far ground, `_3` the far trees, `_4` the far houses; one
  `ticino_<zone>_<n>.zip` per zone) into `mods`, resumes a broken download where it stopped and checks every zip
  by its sha256 before it goes into `mods` (a zip already there and checked is skipped: an update downloads only
  the zips that changed);
- moves Ticino zips the release no longer has to `ticino_download\old` (or deletes them with `-DeleteOld`); a zip
  of a zone the release has no zip of at all (a release still being uploaded) is kept, with a warning;
- moves any user-folder files of the level (`levels\ticino`, `lua\ge\extensions\ticino`, left by tests or older
  versions: they would win over the zips) to `ticino_download\overrides_<date>`;
- clears the game's cache of the level (`temp\levels\ticino`) when the base zip changed;
- turns the Ticino mods back on in `mods\db.json` (BeamNG turns every mod off after a game update);
- installs the streaming helper (`ticino_tools\ticino_helper.exe`), or in server mode the Ticino server
  (`ticino_tools\ticino_server.exe`), writes `settings\ticino.json` if there is none, and puts a
  **Start Ticino (BeamNG)** shortcut on the desktop;
- in **server mode** (the default when the release has the server, see "Ticino server" below) puts only the base zip
  into `mods` and the zone zips into `<user folder>\ticino_data`: the game starts in seconds instead of mounting
  the zones for a minute and a half. Zips already in the other folder are moved, not downloaded again (a rename on
  the same disk; a zip held open by another program is left where it is and reported).

Options: `-Mode auto|server|packs`, `-DataFolder <path>` (server mode: where the zones go), `-ListOnly` (show what
it would do), `-DeleteOld`, `-NoHelper`, `-NoShortcut`, `-KeepCache`,
`-UserFolder <path>` (another BeamNG user folder), `-GameFolder <path>` (BeamNG not in a Steam library),
`-Tag <release>`, `-Uninstall` (removes the zips, the cache, the tools and the shortcut; keeps the settings).
The public release needs nothing; a draft (`-Tag ticino-all-cdae`, test builds) only with the GitHub CLI logged in
(`gh auth login`).

Run the installer again to update. Linux or by hand: put every `ticino_*.zip` of the release into
`<user folder>/mods`, nothing else is needed (the helper runs with `python3 helper/ticino_helper.py`).

## Play

Start with the desktop shortcut (BeamNG goes straight into the map, the server or the helper starts beside it and
stops with the game), or in the game: Freeroam > Ticino. In server mode the map needs the server: start it with the
shortcut (or the Ticino app), not the game alone. The level starts on the lake front of Lugano;
the places made by hand come first in the spawn list, then every village and town. The map on M marks the same sights and has a drive past some of them (Lugano to Morcote, 13 km, no clock).

**Map (M).** In the level ticino the M key (and the pause menu's Map) opens a map of the whole of Ticino instead of
the stock big map, which only showed the 3 km of terrain loaded round the car. Drag to move, wheel or +/- to zoom,
"Car" centres the car, "All" shows everything; type a place in the search box or click a place on the map and
the car goes there. A click anywhere else marks the nearest road, and the button there takes the car to it. The hill climbs and rally stages stand on it with their routes (the game pauses while the map is open; M or Esc closes it). The spawn points carry the names of
the real villages and places near them (swissNAMES3D), sorted by name, in the map and in the game's spawn list.

In packs mode the **first start** after an install mounts about 600,000 new files: the game can show "not responding" for one or
two minutes before the main menu. Wait; it is not a crash. The first time a place is seen the game converts its
shapes and textures (stutters in a new area); the second time they come from its cache. To convert them before
driving, run the warm-up (below, "How it works").

### Hill climbs and rally stages

All five time trials of the Malcantone map (Magliaso - Pura, Penudria, Astano - Banco, the village loop, Novaggio - Aranno), the very same
and with the same leaderboards, twelve hill climbs more (Monte Brè, Monte Ceneri, Tremola, Alpe di Neggia, Bosco Gurin...) and the stages of the Rally del Ticino since
2002 (Valcolla, Isone, Penz, Nara...). Open the map with M: every race is on it, its route and a flag at the start. Click the flag, or **Go** in the list on the
left, and the car goes to the start; a click on a race's name shows its route, length and climb. Drive onto the circle and the game offers the race. The launcher starts the game right there (tab Hill climbs, Ticino). Finished runs are kept in
`settings/magliasina/tempi.json` for the online leaderboards. How they are made: `races.py`.

## Settings

`<user folder>\settings\ticino.json` (default `%LOCALAPPDATA%\BeamNG\BeamNG.drive\current\settings\ticino.json`), read
when the level starts:

```json
{ "preset": "auto", "helper": true, "diagnostics": false }
```

| Field | Values | What it does |
|---|---|---|
| `preset` | `auto` (default), `standard`, `light`, `compact`, `aerial` | `auto`: `compact` on a graphics card with less than 6.5 GB of its own memory, `light` with less than 9.5 GB, otherwise `standard` (the log says which and why). `standard` is the level as built and tested. `compact` is for cards of 4 and 6 GB: the real houses to ~0.8 km and the plain ones beyond, roads to ~1.2 km, trees to ~0.8 km, 15 km of view. `light` is for PCs with little video memory or a slow CPU: houses beyond ~1.7 km as the plain far houses, their details and the walls gone sooner, the large textures not kept loaded, trees shown within 3 tiles (1.2 km) instead of 4, fewer of them at a distance, far ground to 10 tiles instead of 16, far trees to ~9 km (the far houses reach its 25 km of view with their coarse levels). `aerial` is for aerial shots (free camera, drone videos): the camera sees 80 km, far trees reach ~21 km (56 tiles) and far houses the 80 km, with the detailed far shapes within ~5 km, far ground to 20 tiles, and the free camera takes the streaming from 200 m from the car; it costs more video memory and frame time (not measured yet). The near scene (roads, buildings, collision) stays the same. |
| `helper` | `true` (default), `false` | use the helper process when it runs |
| `diagnostics` | `false` (default), `true` | write `ticino_perf.csv` (every terrain move, timings) and `ticino_frames.csv` (frame times every 5 s) to the user folder |
| `stream`, `objects`, `forest`, `pace` | objects of fields | advanced: any constant of `stream.lua`, `objects.lua`, `forest.lua`, `pace.lua` of the same type, e.g. `{"forest": {"RADIUS": 5}}` |
| `level` | object of numbers | advanced: numbers of the level's `stream.json`, e.g. `{"level": {"farRadius": 20}}` |
| `dynamicObjects` | `false` (default), `true` | create the streamed objects dynamic, as BeamNG.Earth does: costs about 5x the frame time standing in a town (each one is drawn into every shadow cascade); for tests only |
| `nightLamps` | `true` (default), `false` | the street lamps' lights at night (`lamps.lua`): the 200 nearest within 600 m of the camera, without shadows. The game switches only the lights that are there when the level starts |
| `dynFlip` | `true` (default), `false` | the streamed objects that do not collide are made dynamic (no redraw of the sun's shadow map, ~20 ms in every frame that adds a static object) and turned static in one frame every `flipEveryMs` (2000) once they are within `shadowRing` (3) tiles of the car, where their shadows are drawn. Nothing is drawn differently. `flipMode` `remake` makes a new static object instead of changing the field |
| `farDynamic` | `true` (default), `false` | the far ground, far trees and far houses are made dynamic and stay so (each one made static redrew the shadow map) |
| `noShadowGroups` | `[]` (default) | for tests: groups of streamed objects that cast no shadow, e.g. `["roads/markings"]` |
| `pacing` | `false` (default), `true` | even frame pacing (from BeamNG.Earth): a frame shorter than the recent frames' 70th percentile waits the rest, so the frames come evenly and the game speed stays steady; costs a few fps; off below 30 fps. Off by default: the PC flights of 2026-11-01 showed no measurable difference |
| `frameGate` | `true` (default), `false` | a frame that changes the scene (objects, trees, collision, a terrain move) runs only after two calm frames that changed nothing: each such frame stays a lone spike, which the game's smoothed clock drops instead of slowing down and catching up (the "scatti") |
| `aiMap` | `false` (default), `true` | `false`: no road map of the whole canton (navigation goes as far as `traffic`'s map): the 57,000 AI roads are deleted at the start. The map of all Ticino took ~27 s at the first jump and kept 1.1 GB in the game's Lua, which every garbage collection walks (the remaining stutters). `true` brings it back |
| `traffic` | `true` (default), `false` | the game's own traffic (chosen at the level's start or from the radial menu): the game gets a map of only the roads on the ground round the car, made again when the ground moves (`traffic.lua`). With the automatic number there are 12 to 20 cars (2 a processor core, fewer when the game gets slow); a number you choose stays as it is. `false`: no road map, no AI cars |
| `signWarm` | `true` (default), `false` | `true`: the sign plates of a zone's sign shapes are loaded a few a frame before the shape appears, instead of all in one frame (a 200-300 ms stutter the first time a zone's signs come) |
| `grassCells` | `true` (default), `false` | `true`: the verge grass (three quarters of the forest's items, drawn to 30-50 m) is made in squares of 128 m within 160 m of the camera; `false`: in whole tiles of 384 m round the car's |
| `forestPassMs` | number, default `15` | milliseconds of Lua a frame may spend on trees (30 up to 2026-12-23) |
| `signHoldMb` | number, default `400` | the shop signs' large textures are loaded one at a time before their shop front appears and kept, up to this many MB (counted by material: about half of it in memory); `0`: all in the frame of the shop front |
| `baseCache` | `true` / `false`, default `true` | the ground's colour map of the next terrain window is given to the game already cooked, in the game's own texture cache; `false`: the game cooks it in the frame of the move (~50 ms more) |
| `terKeep` | `true` / `false`, default `true` | the other terrain textures stay loaded between two moves of the terrain window; `false`: the game reads them again at every move (~15 ms more) |
| `kindWarm` | `true` (default), `false` | `true`: one material of every kind of the level's art is drawn behind the start's pause |
| `texWarmDds` | `true` (default), `false` | `true`: the materials of the level's art whose textures are DDS are drawn once behind the start's pause too, so their first draw does not come while driving; `false`: only those with a PNG (as on 2026-12-23) |
| `terrainShadows` | `true` (default), `false` | `false`: the terrain casts no sun shadows (BeamNG.Earth: each terrain move redrew the sun's shadow map, up to 1/3 s on slow GPUs); for tests until checked against screenshots of the mountains |
| `terMode` | `window` (default), `pieces` | not tried in the game yet. `window`: the one terrain block that follows the car is also what is drawn. `pieces`: that block is only the ground the car drives on, and the drawn terrain is a grid of small blocks round the car, at most one made or moved a frame |
| `terPiece` | `256` (default), `128`, `512` | with `terMode` `pieces`: samples a side of a drawn block (5 x 5 of 384 m, 9 x 9 of 192 m, 3 x 3 of 768 m). The other fields of `terpieces.lua` go in `"pieces": {...}` |
| `viewKm` | `60` (default; `light` preset 25), `0` = the level's 12 km | how far the camera sees. The base carries the far ground in coarser levels to the whole of Ticino (`farlod/`, 1.5 / 3 / 6 / 12 km tiles beyond the 6 km of far tiles, ~500 more drawn tiles): without them in the base nothing changes |
| `treeKm` | `15` (default, 40 tiles; `light` preset 9), `0` = none | how far the woods reach. Up to ~0.8-1.1 km the trees are the game's Forest (the ones that stand alone to ~1.5 km); beyond it, from the base's `fartrees/`: static shapes of tree clumps drawn from the Malcantone's far trees, one per 384 m tile out to ~3-4 km and one per 1.5 km block (coarser clumps) beyond, no collision, made like the far ground, so driving adds no Forest frames for them |
| `fog` | `6e-5` (default), `0` = the level's 1.3e-4 | haze density with the far levels: 45 % at 10 km, 70 % at 20 km, 90 % at 40 km |
| `bldKm` | the view distance (default: `viewKm`, 60 km; with an older base without the coarser levels 15), `0` = none | how far the houses reach. Up to ~2.3 km (6 tiles) they are the streamed buildings; beyond, from the base's `farbld/`: the same houses as plain shapes made from the level's own buildings (their roofs with plain walls, one shape per 384 m tile out to ~3-4 km; one box per house in the roof's colour, one shape per 1.5 km block, beyond), then, as far as the far ground gets coarser, blocks of 3, 6 and 12 km where the houses of each 16, 32 or 64 m cell are one box of their plan area, height and colours, each box standing on the far ground the game draws under it (never buried in a valley the coarse ground fills). No collision. A streamed house leaving the radius goes only once its far shape is there, a block that splits or merges goes only once the shapes that replace it are there, and after a jump the far shapes stand in for the streamed houses until they are made |
| `followFreeCamera` | `true` (default), `false` | the streaming (terrain, objects, trees, far ground, far houses) follows the free camera (Shift+C) once it is more than `freeCameraAwayM` from the car. Meanwhile the game is paused, since the car's surroundings are left behind; it goes on when the camera is back near the car and the car's ground and collision are made again. Within that distance the streaming stays with the car and nothing pauses |
| `freeCameraAwayM` | `500` (default; `aerial` preset 200) | metres between the free camera and the car before the streaming follows the camera (it comes back to the car at 80 % of it) |

Advanced fields that were measured on the PC (October 2026), with their defaults:

| Field | Default | What it does |
|---|---|---|
| `forest.BLOCK` | 3 | the trees of 3 x 3 tiles share one Forest and change in one frame: each frame that changes a Forest costs the engine ~200 ms whatever it adds, so fewer, bigger changes (1: one Forest a tile, 4x more such frames in a drive) |
| `forest.HYST` | 1 | a tile keeps its trees until one ring beyond where they belong (no change on every ring crossed) |
| `forest.RADIUS` | 4 | tiles (384 m) round the car with trees |
| `forest.SHAPE_VARIANTS`, `forest.SPLIT_ITEMS` | 4, 2000 | a tree shape with many live items gets up to 4 spellings of its path (`dir/./name`), a new one only per 2,000 items, so a Forest change touches a quarter of the population (BeamNG.Earth); 1 = off |
| `gcPace` (top level) | `true` | the game's full Lua garbage collections (100-300 ms) are paced away in small steps while driving and done while paused (BeamNG.Earth `gcpace.lua`) |
| `stream.BURST_EVERY_MS`, `stream.BURST_MS` | 1000, 4 | objects, trees and far ground come in bursts of 4 ms, once a second with a short queue, every 34 ms with a long one (measured with `dynFlip`: without it use 20 and 200) |
| `stream.BURST_DEL_MS` | 1 | of each burst, for removing the objects the car left behind |
| `stream.BURST_EVERY_SLOW_MS`, `stream.SLOW_MPS` | 34, 4 | a burst every 34 ms while the car is slower than 4 m/s |
| `stream.BURST_QUEUE_REF` | 300 | more than this many objects waiting shortens the time between bursts (down to 34 ms) |
| `objects.COL_AHEAD_M` | 160 | the invisible collision is made this far along the car's way, for fewer rebuilds; 0 = the 3 x 3 square of cells round the car |
| `objects.VIEW_K` | 3 | roads, walls and house details live up to 3 times the distance their shape was planned to be drawn at, instead of the whole radius of their group; 0 = the whole radius, more objects and memory |
| `objects.SPLIT_MS` | 2 | the work when the car enters another tile, in slices of this many ms a frame; 0 = all in one frame |

A file that is not valid JSON is ignored (the log says so). Tables indexed from 0 (`forest.SHARE`) cannot be set from
JSON. `ticino_stream_cfg.json` in the user folder root still overrides everything (tests only).

## How it works

| What | Size | Where in the zips |
|---|---|---|
| Zone (build unit) | 4 x 4 terrain blocks = 7,680 m, built by the full pipeline with an overlap | one `ticino_<zone>_<n>.zip` |
| Terrain block (data unit) | 1,280 x 1,280 samples at 1.5 m = 1,920 m | `blocks/terrain/t_<bx>_<by>.bin` |
| Tile (objects, trees, window step) | 256 samples = 384 m | `tiles/o_<cx>_<cy>.json`, `tiles/t_<cx>_<cy>.trees.json` |
| Terrain window in the game | one TerrainBlock of 1,024 x 1,024 samples (1.54 km; the level is built for 2,048, settings `level.window`) | written to `<user>/temp/ticino/` |
| Base colour of the open ground | 4 samples a pixel, one combined map for the window (woods, banks and concrete in their own colour, `stream.json` `baseFlat`) | `blocks/base/<texture>_<bx>_<by>.rgb` |
| Lakes | WaterBlocks of 25 m cells, one lattice and one level per lake for all the zones | `main/MissionGroup/level_objects/Water` (base) |
| Far ground (outside the window) | a mesh every 12 m per tile, vertex colours, the far ground's own normals (continuous across tiles), no collision, 16 tiles round the car | `farlod/l0_<cx>_<cy>.cdae` (base, `stream.json` `farFine`; the slices' `far/f_<cx>_<cy>.cdae` are its source, in `far_<zone>_1.zip` on the draft only) |
| Far houses (beyond the buildings' 6 tiles) | the level's own houses: roofs with plain walls per tile; one box per house per 1.5 km block beyond ~4 km; vertex colours, no collision | `farbld/b_<cx>_<cy>.cdae`, `farbld/l2_<bx>_<by>.cdae` (base) |
| Collision cell | 64 m, the level's own meshes as collision only (roads exact, skin and houses simplified), ProceduralMesh pieces of at most 1,200 triangles per ground type, 3 x 3 cells round the car | `col/c_<i>_<j>.bin` |

The streamer is the GE extension `ticino_stream` (`mod/lua/ge/extensions/ticino/`, loaded by
`mod/scripts/ticino/modScript.lua`; it does nothing outside the level `ticino`):

- **Terrain.** One TerrainBlock follows the car. The window is 4 tiles (1,024 samples) since 2026-12-21 and moves by
  2 tiles when the car's tile leaves its middle two, about every 770 m on a straight drive (a quarter of the 2,048
  window's work a move: ~26 ms of Lua instead of ~100). With `{"level": {"window": 2048}}` it is 8 tiles, moving by
  4 when the car leaves the places 2..5. The next window (`.ter` and base map) is put
  together from the blocks over 15-30 frames (4 ms of Lua a frame, `terwin.lua`, `png.lua`), or by the helper on
  another core, and swapped in by `terrainFile` + `postApply` (the way BeamNG.Earth moves its block).
  `{"level": {"window": 512}}` is the smallest window (768 m, 2 tiles, files always in Lua): it moves by one tile each
  time the car is 240 m from its middle, so the car can be 140 m from its edge.
- **Terrain in pieces** (`terMode` `pieces`, `terpieces.lua`). The moving block is not drawn; a grid of small blocks is,
  each with its own `.ter` and base map, so a move of the grid is spread over many frames. Neighbours overlap by 4
  samples, because a block of N samples has only N - 1 squares. The far tiles hide only under real ground, and the
  moving block is drawn again whenever a piece near the car is missing.
- **Objects.** Each object is shown within its group's radius in tiles (street props 2, roads and walls 5,
  buildings 6). They come in a wave: the tiles next to the car first, the far ones after, at most one heavy object
  a frame (`objects.lua`). Heavy shapes are cut into 192 m pieces at build time so a piece is cheap to make.
- **Collision.** `be:reloadCollision` costs about 0.15 us a ProceduralMesh triangle, so the drawn shapes do not collide;
  the 3 x 3 collision cells of 64 m round the car do, with the right ground type for the tyres. Small street clutter
  never collides. No rebuild runs within 3 frames and 150 ms of a terrain swap.
- **Forest.** Every tile's trees are made within 4 tiles of the car, all of them near, a share far (`forest.lua`).
- **Far houses and far trees.** Beyond the streamed buildings and the Forest, static shapes with no collision drawn
  from the base (`farbld/`, `fartrees/`): one per tile near, one per 1.5 km block far, made a few a frame like the far
  ground. Whatever changes from one to the other stays until its replacement is there, so a town never opens a hole.
- **Jumps.** A spawn or a teleport far away pauses the game, makes the window and the near objects at once, and goes
  on.
- **Free camera.** The streaming follows the free camera (Shift+C) once it is more than 500 m from the car (setting
  `freeCameraAwayM`), with the game paused until the camera is back and the car's ground is there again. Any camera
  more than 1.5 km from the car (twice `freeCameraAwayM` if that is more) takes the streaming along too, whether the
  game reports it as the free camera or not. The log says `free camera on` / `off` with the distance to the car, and
  `free camera away from the car` / `back at the car` when the streaming moves.
- **Rivers and small lakes.** `ticino_rivers` (`rivers.lua`) makes the `River` objects and the `WaterBlock`s of the small lakes round the camera
  (`rivers.json`, written by `region_base.py`: rivers within 1.8 km, 4 km when 20 m wide or more; ponds within 2 km, lakes of 2 ha and more within 6 km). Only the
  big lakes stay in the base scene. `settings/ticino.json` `"rivers": false`: none. Console: `ticino_rivers.stats()`.
- **Traffic lights.** `ticino_lights` (`lights.lua`) makes the signal heads within 600 m of the camera and switches their
  lamps by itself (`lights.json`, from the zones' step `traffic_lights`), so they work without an AI map; with
  `"aiMap": true` it also gives the game's own system the signals within 1.5 km, in step with the lamps, and the AI cars
  stop. The merged signals are in `ai/signals.json`, not where the game loads them by itself. Settings
  `"trafficLights": false`: none. Console: `ticino_lights.stats()`, `ticino_lights.near(5)`.
- **Warm-up.** Optional, from the console inside the level: `extensions.load('ticino_warmup')` loads once every shape
  of the zones within 3 km and cooks the sign textures, so the game writes its cache now instead of stuttering the
  first time it sees them (about 15 min a region; drive elsewhere and run it again there).
- **Map.** `worldmap.py` (in the base build) draws the map tiles from the far ground's vertex colours (every zone,
  6 m a pixel at the finest of 7 levels, ~900 JPEG tiles, ~40 MB in `levels/ticino/map/`) and the AI roads by class;
  `ticino_worldmap` (`worldmap.lua`) points the stock big map's `toggleBigMap` / `enterBigMap` at the page
  `mod/ui/ui-vue/mods/ticino/TicinoMap.vue` while the level runs (the way BeamNG.Earth replaces it), and puts them
  back when the level ends. Spawn names: `worldmap.spawn_names`, written to the release beside the base as
  `spawn_names.json`.
- **Helper.** `helper/ticino_helper.py` (or `ticino_helper.exe`) makes the terrain windows with numpy, byte for byte
  what the Lua makes (`tests/test_helper.py`), and keeps the 8 the next move can need ready. It talks to the mod only
  through files in `<user>/temp/ticino/helper/` (`ticino/helper.lua`). Without it the Lua makes them, as before.
  Only data can be made outside the game: everything in the scene (terrain swap, objects, forest, collision, the AI
  map) has to run on the game's own thread.

## Build

All builds run on GitHub Actions (the cloud sessions cannot reach swisstopo), on the branch `ticino`:

| Workflow | Started by (push of) | Does |
|---|---|---|
| `zone_build.yml` | `zone_stamp.txt` (zones in `zone_list.txt`) | the full pipeline of the Malcantone level (beamng/pipeline) for each zone (`MAGLIASO_ZONE`): every zone goes on by itself in `zone_finish.yml`, one job for the downloads, the stages and the finishing steps, up to three more for the steps that do not fit in it (which steps run in a zone: docs/finish_steps.md, "Ticino zones"); the big zones start first (`zone_order.py`); zips on the draft of `zones_release.txt`, a zone over 2 GB in two (`ti_1_0.zip`, `ti_1_0_part2.zip`) |
| `ticino_all.yml` | `all_stamp.txt` (zones in `all_list.txt`; `[all base]` in the commit message: base only) | per zone `region_slice.py` -> `ticino_<zone>_<n>.zip` (and `far_<zone>_1.zip`, the source of the base's far ground, never published), then `region_base.py` -> `ticino_base_<n>.zip` (scene, welded AI roads, signals, at most 6,000 parking spots, materials, info.json with every spawn, stream.json), on the draft `ticino-all` |
| `ticino_tools.yml` | `install/**`, `helper/**`, `tools_release.txt` | `helper_ticino.zip` (exe) and `installer_ticino.zip` on the release named in `tools_release.txt` |
| `ticino_helper.yml` | `helper/**` | test pack of the helper with the Lua as user-folder override, draft `ticino-helper` |
| `ticino_publish.yml` | `publish.txt` | copies the 90 zips of the draft `ticino-all-cdae`, the installer (pointed at `ticino-v1`), helper, server and app to the public pre-release `ticino-v1` (not latest); change `publish.txt` and rerun to update it |

The zone grid and what every zone shares (terrain heights, layers, forest and ground types) are fixed in
`zones/ticino_plan.json` (`region_plan.py`; lists append only), so the slice jobs never need each other.

Files: `zones.py` (the grid), `region_plan.py`, `region_slice.py`, `region_base.py`, `region_net.py` (AI road
welding across zone edges, signals, sites), `collision.py`, `cdae_cut.py` (cuts shapes that are compiled already);
`cdae.py` (the `.cdae` writer, from BeamNG.Earth) and `dae2cdae.py` (every zone shape compiled to `.cdae`, see "Shapes
shipped compiled") are the Malcantone's, in `../pipeline`,
`zipremote.py` (zips read by HTTP range), `blocks.py`, `region.py`, `pack_region.py` (the older one-job region),
`helper/`, `install/`, `mod/`, `tests/` (`sim_stream.lua`: the mod driven outside the game with the game API stubbed,
`python tests/luajit.py tests/sim_stream.lua <level folder> <seconds>`; `test_helper.py`, `test_ter_pieces.py` (the terrain
modes: holes, slits, one block a frame, on a small made-up level), `test_region_net.py`,
`test_compiled_zones.py`, `forest_rows.lua`, `shape_file.lua`, `wave_order.lua`).

**Zones with compiled shapes (2026-12-22).** The zones are built by the Malcantone's own pipeline, which compiles the
shapes and lightens them (`perf_*`) before the slice. `region_slice.py` takes both kinds: a `.cdae` is cut by
`cdae_cut.py` with the rules of the `.dae`, and the light collision shapes (`x_col.cdae`) feed the collision cells and
are not shipped. A row of `t_<cx>_<cy>.trees.json` is `[type, x, y, z, yaw, scale]`, with two angles more for an item
that leans (rock faces, guard rails and verge clumps on slopes: `region.forest_turn`, `forest.lua`). `stream.json`
`forestNear` lists the types made only in the car's tile and the ones round it (the verge grass, drawn to 30-50 m).

## Shapes shipped compiled (.cdae, 2026-10-29)

The game imports a Collada `.dae` the first time it shows it (about 0.1 s, the biggest up to 46 s) and keeps a
compiled copy in `<user>/temp/.../*.cdae`. With 13,707 `.dae` (27 GB of XML) in the zones that was 30 s of stutter in
every new zone, or a warm-up of 968 s for one region (HANDOFF of 2026-10-28, point 3). Now `region_slice.py` compiles
every shape of a zone with `../pipeline/dae2cdae.py` after the collision cells have read them, and ships only the `.cdae`; the
base compiles the shared shapes and points the scene at the slices' `.cdae`. The game loads a `.cdae` as it loads its
own cache: no import, no warm-up (`warmup/<zone>.json` lists only what is left as `.dae`: the game's own props).

- What is compiled: the shapes `bng.write_dae` writes (one node per detail level `<name>_a<size>`, one triangle list per
  material, normals, uvs, vertex colours): all the zones' shapes. Left as `.dae`: forest shapes (`managedItemData.json`)
  and shapes with prebaked imposters beside them (`x.dae.imposter.dds`), anything else the parser does not know.
- Same picture: the same triangles, detail levels and sizes, materials, normals, uvs and colours (`../pipeline/tests/test_dae2cdae.py`
  on a whole zone: 709 of 709 identical), laid out as the game lays out its own cache (`cdae.py`). Against 33 `.cdae`
  the game itself wrote (`--golden`): identical positions, normals, colours and triangles; tangents differ on 2.5 % of
  the vertices, all where the uvs are degenerate (no texture gradient to follow).
- Smaller: zone ti_0_8, 396 MB of `.dae` -> 190 MB of `.cdae` (in the zip 74 -> 86 MB: binary floats compress less).
  709 shapes in 8 s on 4 cores.
- Mixed installs: `objects.lua` takes the `.cdae` when it is there and the `.dae` when a tile names a `.cdae` that is not
  installed (an older zone zip beside a newer base).
- By hand: `python ../pipeline/dae2cdae.py <level folder>` (or `--one in.dae out.cdae`).

## Measured

On michi's PC (RTX 4070, 2560 x 1440, BeamNG 0.40.3-0.40.4), October 2026:

| Run | Result |
|---|---|
| Lugano, free camera at 20 m/s, 64 m collision cells | collision rebuilds 25 ms (max 35), terrain move 0.23 s every ~1.5 km |
| Motorway Lamone-Maroggia, 33 m/s | 8 of 65 five-second spans with a frame over 100 ms, all of them terrain moves |
| AI car round Magliaso, up to 166 km/h | 1 of 61 spans with a frame over 100 ms |
| All Ticino, after the spawn | about 1 min of stutter (12 s first window, 28-30 s AI map), then 100 fps |
| Lugano standing still, fresh install, empty cache (2026-10-31) | queues empty after ~2 min, then 84.4 fps (1 % low 60, worst frame 17 ms); Italy at the same settings 81.0 |
| Free camera from Manno north at 33 m/s, 300 s (2026-10-31, 83fabe4) | 94.2 fps, 87 frames over 50 ms, 25 over 100 ms (terrain moves, a few forest changes and heavy objects) |
| Same flight, 240 s, 2 m over the ground, 0.41.0, 87 zones, second of two flights each (2026-12-21, 9cc4f93) | window 2048: 88.3 fps, 280 frames over 50 ms, 52 over 100 ms, worst 489 ms; window 1024: 91.8 / 190 / 29 / 305; + GC pacing: 92.2 / 144 / 17 / 326; + 4 tree spellings: 92.4 / 155 / 14 / 188 (the defaults since). The flights ran on the zips of `ticino-all` (no .cdae): the slowest frames left were shapes imported from .dae (terrain skin, merged props, rails, roads), 100-450 ms each |

## Troubleshooting

- **The game loads West Coast USA instead**: an old `levels\ticino\info.json` in the user folder; run the installer
  (it moves user-folder overrides out).
- **Not responding at the first start**: see "Play". `beamng-launcher.log` has the exit code if Windows closed it.
- **Missing textures or grey objects after an update**: run the installer (it clears the level's cache on a new
  base), or delete `<user>\temp\levels\ticino` by hand.
- **Is the streamer running?** `beamng.log` has `ticino` lines (`streaming on`, `settings: ...`, `jump: window at`).
  In the console: `ticino_stream.status()`.

## Ticino server (server mode)

In server mode only the base packs (`ticino_base_*.zip`: the level, materials, textures, Lua, the far ground, trees and
houses) are in
`<user>/mods`; the 87 zone packs (51.6 GB) stay in a data folder (`<user>\ticino_data` by default). While the game
runs, `ticino_server.exe` (`server/ticino_server.py`) puts the files of the tiles round the car into
`<user>/temp/ticino/srv/` (objects and trees files, collision cells, far ground, and every level shape converted to
`.cdae` by `dae2cdae.py`) a few rings ahead of the car, lists the finished tiles in
`<user>/temp/ticino/helper/ready.json`, deletes the farthest tiles when the cache is over `cacheGB`, and makes the
terrain windows as the helper does (it replaces the helper). `ticino/files.lua` in the mod reads from there and skips
a tile until it is listed; tiles that come late are asked for again in groups, and at a jump the mod waits
(`SERVE_WAIT_MS`) for the rings round the car.

Why: with the packs in mods the game mounts all of them at every start (596,326 files: about 85 s before the menu),
and the first time it meets a shape it parses the Collada file and writes its own `.cdae` cache. With the server the
game mounts one pack and loads every shape as `.cdae`.

Measured on DESKTOP-OUPOLOA (0.40.4, 2026-10-31, RTX 4070):

| | packs in mods | server |
|---|---|---|
| game start (mods mounted) | ~85 s | 4 s |
| Lugano standing still, settled | 84.4 fps, 1% low 60.1 | 79.6 fps, 1% low 64.8 |
| flight at 120 km/h, 5 min | 94.2 fps, 25 frames > 100 ms | 93.5 fps, 15 frames > 100 ms |

The installer sets it up (`-Mode auto`, the default when the release has `server_ticino.zip` and a base that can be
served): zones into the data folder, `ticino_tools\ticino_server.exe` with `ticino_tools\ticino_server.json`
(`user`, `data`, `tag`, and optionally `cacheGB`, `workers`, `dae`), and the shortcut starts the server with
`--game-pid`, so it stops and deletes its files when the game ends. If a server is already running (for example
from the Ticino app), the shortcut does not start another one. By hand:

    ticino_server.exe [--user <BeamNG user folder>] [--data <folder>] [--game-pid <pid>]   run (Ctrl+C stops and cleans)
    ticino_server.exe download [--tag ticino-all] [--zones ti_0_0 ...]   the release's packs: zones to data, base to mods
    ticino_server.exe adopt     move the zone packs already in mods to the data folder (nothing moves while one is open)
    python server/ticino_server.py ...   the same from the repository (Linux; numpy needed)

Without the server and with the packs in mods nothing changes (packs mode, `-Mode packs`). A base pack without the
server Lua (`lua/ge/extensions/ticino/files.lua`) cannot be served: the installer then falls back to packs mode.

## With others: BeamMP

The Ticino runs on a BeamMP server of its own: [beammp/README.md](beammp/README.md) says what goes on the server and how a
player starts the game (`Start Ticino Online.bat`). The mod's side is `mod/lua/ge/extensions/ticino/mp.lua`; the ideas are
BeamNG.Earth's (`mod/THIRD_PARTY.md`). Tested outside the game only (`tests/test_beammp.py`, `tests/test_hop.py`).

## State and open work (2026-12-21)

Done: all 87 zones in one level, the streamer with wave loading, 64 m collision cells, the helper, settings, the
installer, shapes shipped as .cdae, static streamed objects and bursts (standing still as fast as Italy). Open:

- Driving fast: 14 frames over 100 ms in 4 minutes at 120 km/h (2026-12-21, on zips without .cdae). Left: the
  terrain move's own engine frame (RenderShadows 70-145 ms; `terrainShadows` false to be checked against mountain
  screenshots) and shapes imported from .dae; the flight is to be repeated on the .cdae build. A long jump (teleport)
  pauses the game about 10 s.

- **AI map.** The game builds the AI map from the 57,298 AI roads, which take their heights from the terrain: only
  the window has terrain, so outside it the AI nodes sit at height 0, signals there find no road (left out by `lights.lua`)
  and AI traffic works only round the spawn; the same roads cost the 12 s first window and the 30 s map read. Fix in
  progress: a precomputed AI map loaded with `map.reset(nodes)` and no AI roads in the scene.
- Floating origin (coordinates reach 75 km from the origin: no jitter seen so far).

Credits: the terrain swap, ground cover flush, runtime objects, pause and the `.cdae` writer follow BeamNG.Earth
(TecnaGamer, MIT, `mod/THIRD_PARTY.md`). Data: swisstopo, the cadastral survey of Ticino, OpenStreetMap
contributors. Licence of the map: CC BY-NC 4.0, as the rest of the repository.
