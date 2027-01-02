# Ticino Drive, the Godot game

A driving game on the Ticino map of this repository. It reads zone packages made from the BeamNG level
(`godot/export/` writes them, [`../FORMAT.md`](../FORMAT.md) is the format); nothing of BeamNG is in here.

**Godot 4.8-stable, pinned.** Forward+, Jolt, GDScript. Move to a 4.8.x fix release when one comes out, on purpose and
after the tests below.

## Use

```
# an exported zone folder -> res://zones/<zone>/ (for the editor) and <out>/<zone>.pck; only what changed is made again
godot --headless --path godot/game --script res://tools/build_pack.gd -- <zone folder> [<out folder>]

# play: the .pck files in a folder `zones` beside the game, in user://zones or given by hand
godot --path godot/game -- --packages=<folder> --spawn=magliaso --diag=1

# a build for Windows (export templates of 4.8-stable installed); put the .pck files in `zones` beside it
godot --headless --path godot/game --export-release Windows <folder>/TicinoDrive.exe
```

M opens the map of Ticino: swisstopo's national map, from the whole canton to the house numbers. Type a street and a number (or a village, a pass, a lake), Enter, Enter again,
and the car stands in front of the house; a click goes to the nearest road. R (Back) puts the car on the nearest road, in a race at its last checkpoint.

It opens on the menu, over the car at the last place; with `--spawn` it goes straight to driving. Esc: menu with the places,
the controls (each can be changed; kept in `user://controls.cfg`), picture, volumes and credits. F3: diagnostics. F11: full screen.
Enter (cross down on a gamepad) starts the hill climb whose start one stands at, or starts it again. V changes the car, T turns ABS, traction and stability control off, F is the drift mode, G the kind of gearbox (automatic, sequential, H lever), E and Q shift,
in the fighter W and S are the engine, arrows or A and D the stick, Shift the afterburner, G the gear, F smoke, T the assist.
P, both sticks pressed or the menu entry "Camera libera": the free camera (`car/free_camera.gd`), a drone for looking and photos, 1 to 3,600 km/h with the wheel; its keys are on the controls page.
The mouse and the right stick move the view, which swings back behind the car 1.5 s after the last touch while it drives (`ChaseCamera.turn_look`, `Controls.take_look`; speed and up/down on the controls page).
L (cross right) is the high beam at night, X is the clutch, 1 to 6, 9 (reverse) and 0 (neutral) are the lever, H is the horn. `--mute=1` and `--rumble=0`: no sound and no vibration (tests on a
player's PC).

## Parts

| File | What it does |
|---|---|
| `world/slow_frames.gd` | Only with `--slow=<ms>`: the log names every longer frame and where its time went (scripts, physics, drawing, waiting), and the means every 5 s; `each` names the scripts and parts, `walls broken` how many so far. To compare: `--traffic=0` empties the roads, `--far_roads=0` hides the coarser levels of the roads |
| `world/surfaces.gd` `_many` | Only to measure: `--many=early` or `--many=small` draw merged surfaces another way |
| `world/black_box.gd` | What the log holds when the game stops for good: settings and driver at the start, place, speed and card memory every 10 s, and a thread of its own that says when no new picture came for 6 s. Every line goes to the disk at once (`flush_stdout_on_print`) |
| `world/levels.gd` | The fine detail levels of far houses, roads and walls are not on the graphics card; a coarser one stands in until they are back. `tests/levels_test.tscn` drives past and looks for gaps; `--levels=all` keeps everything |
| `--background=1` | For tests on a PC that somebody uses: the window never takes the mouse or the keyboard |
| `world/surfaces.gd`, `shaders/detail.gdshaderinc`, `textures/` | Fine relief, roughness, stains, streaks and moss on roads, ground and walls, over what the packs bring: two pictures for the whole map, drawn by the Rust tool in [`../texgen`](../texgen/README.md). A material gets its kind by its name when its zone's ground is loaded. `walk_*.png`: the asphalt of the pavements (from `beamng/pipeline/kerb_textures.py`), given to zones made before the step `stone_kerbs`. The roads: `TONES` gives the asphalt and its wear their tone (0.085 linear, dark blue-grey); the paint is chipped (`paint_add`), the edge crumbles on the band `mp_wear_edge` (`edge_add`, its u runs from the edge inward), the verge layers of the ground (`VERGES`) show earth and grit. With the option off only the tone stays |
| `shaders/mountain.gdshaderinc`, `textures/crag.png` (`tools/make_crag.py`) | The mountains above 1,300 m: where bare rock looks out of the meadow, broken rock without stretching, one alpine meadow; the same rule for near ground, blades and far view |
| `shaders/house.gdshaderinc`, `textures/house_*`, `openings_*`, `cells_*` | Fronts of the generated houses, laid by the place on the map: plaster in three ages (`bld_plaster_fine`, `_trowel`, `_old`), five kinds of slabs (`bld_panel_gneiss`, `_travertine`, `_concrete`, `_pale`, `_dark`) and of bricks (`bld_brick_dark`, `_red`, `_orange`, `_yellow`, `_white`), stone, roofs, and windows with depth behind the glass. The pictures come from `beamng/blender/openings.py` and `house_cells.py` through `tools/make_house_textures.py` |
| `world/draw_ahead.gd` | One tiny sample of every kind of thing (shader and vertex format) in the first pictures, so that no graphics program is built while driving. `tests/kinds.gd` lists the kinds; a new one of the exporter has to be added to `WORLD` |
| `ui/settings.gd`, option "driver" | Vulkan or Direct3D 12 from the next start: written to `user://driver.cfg`, which Godot reads before it picks the driver (`project_settings_override`). "Automatico" removes the file. If a driver chosen there does not start, delete that file |
| `world/world_origin.gd` | Floating origin: positions are a whole tile (384 m) plus a local rest; the scene moves by whole tiles |
| `world/world.gd` | Streaming: workers load and put together, the main thread adds nearest first with a time limit a frame |
| `world/terrain_mesh.gd`, `shaders/terrain.gdshader` | Terrain: six flat grids shared by all tiles, heights from a texture, edges that match the coarser neighbour. Collision: height field, triangles where there are holes |
| `world/col_cell.gd` | Reads BeamNG's collision cells (`TCC1`, `TCC2`), one body per ground type |
| `world/far_view.gd`, `shaders/far.gdshader` | What is seen beyond the real tiles, out to the whole canton: a quadtree of coarse ground, woods and houses that gives way to the real tiles without holes |
| `world/far_wood.gd`, `shaders/far_wood*`, `tree_shadow*`, `trees/far_wood.json` | The woods beyond the real trees (1,536 m) tree by tree, out to some 6 km: read from the far view's closed surface, which is no longer drawn there; beyond, that surface wears a picture of crowns. And the shadows of all trees from the end of the sun's shadow map to 4.6 km: each tree's flat picture as the sun sees it, laid on the slope. Trees outside the woods come from the tiles' own object files, a moment later. `--far_trees=0`, `--far_shadows=0`, `--far_lone=0`: without, to measure |
| `world/tree_library.gd` `_fill`, `shaders/tree.gdshaderinc` `tree_tint`, `world/surfaces.gd` `under_trees` | Closed, dark woods on the slopes: crowns in the gaps from 170 m on, darker and more varied trees in woods, ground in their shade from afar. `--fill_woods=0`: without the crowns, to measure |
| `world/instance_chunk.gd` | Trees, grass, rails: many in one draw, each with its own detail level by its distance (in `shaders/world.gdshaderinc`) |
| `world/tree_library.gd`, `world/tree_field.gd`, `trees/`, `shaders/tree*` | The trees: made by `../trees` ([README](../trees/README.md)), put in the place of the packages' simple ones when a tile loads; near ones as models that thin out with the distance, far ones as flat pictures |
| `shaders/fade.gdshaderinc` | Soft changes: on the last ring of tiles the real thing and the far one are both drawn and share the pixels |
| `world/zone_index.gd` | The packs: `<zone>.pck` with its `.part1.pck`..., `far.pck`, `textures_<n>.pck`; put them all in `zones` |
| `shaders/world*` | Everything else: our own shaders, because loading `StandardMaterial3D` on threads can hang |
| `world/daylight.gd`, `shaders/sky.gdshader` | Sun, moon, sky, clouds and air, all from the hour and the weather; shadows and the engine's effects as the player chose |
| `world/light_field.gd`, `shaders/light_*.glsl`, `shaders/light_field.gdshaderinc` | The light in the shade (menu row "Luce indiretta"): a grid of 3 m round the player, 5 x 5 tiles, the middle 3 x 3 lit, 48 m high from the ground of each place. It knows how much of the sky a place sees and what the sunlit ground and walls round it throw there. The card makes it from the terrain, the collision cells and the trees, a little each frame; nothing of it is in the packs. Every surface shader ends with `LIGHT_OF_THE_PLACE`. Beyond the grid all shade has the one light of `daylight.gd` |
| `world/car_mirror.gd` | What the player's car mirrors: a small picture to all sides of the houses, trees and hills round it, one side a picture and only while it moves (option `paint_mirror`) |
| `world/film.gd` | The camera's part of the picture, each a row of the menu: motion blur (`blur_effect.gd`, `shaders/motion_blur.glsl`: a compute step from depth and the camera's way; the own car stays sharp), exposure that follows the light, focus, film colours with dark corners and grain (`shaders/film.gdshader`, under the panels) |
| `world/weather.gd`, `shaders/rain.gdshaderinc`, `rain_drops.gdshader`, `bolt.gdshader` | Rain and thunderstorms (menu row "Meteo", the last three): drops in two boxes round the camera, a picture of the roofs (64 x 64 squares of 2 m, asked with rays from above) that keeps what is under a bridge dry, wet paint and glass with wipers, lightning, thunder after its distance, their sounds. How hard it rains, how wet and how dark it is, is `daylight.gd`'s. Rows "Lampi" (`flashes`) and "Gocce di pioggia" (`drops`) |
| `world/tyre_smoke.gd` | Smoke of sliding tyres, dust on loose ground, spray on a wet road, from the wheels' numbers; `shaders/smoke.gdshader`, `smoke_move.gdshader` |
| `world/skid_marks.gd`, `shaders/skid_mark.gdshader` | The rubber that sliding tyres leave on asphalt, concrete and cobbles: strips that keep their tile, so they stay until the game ends (the oldest go after some 9 km). On a wet road hardly any |
| `car/exhaust.gd`, `shaders/exhaust_fire.gdshader`, `exhaust_smoke.gdshader` | Pops of the exhaust when the foot leaves the gas, in fast shifts up and at the limiter: a tongue of fire and small clouds that the eye's ray goes through, a flash on the road, the sound (`CarSound.pop`). How much each car bangs: `CarSpec.pops` |
| `shaders/surface.gdshaderinc` | The wet road and its puddles (menu row "Strade"), called last in the world's and the terrain's shader. The grip is `Tyre.wet`, set by `world/weather.gd` (row "Strada bagnata più scivolosa" in "Cambio e aiuti") |
| `world/lake_mirror.gd` | The lake as a true mirror (menu row "Lago a specchio", off at first): the scene once more from under the water at half the size, only while a lake is in the picture |
| `world/graphics.gd` | Autoload Graphics: the player's choices for the picture (`OPTIONS`, `get_option`, `set_option`), kept in `user://graphics.cfg`. The four levels are `PRESETS`; changing a single row makes it "Personalizzata" |
| `world/ray_tracing.gd`, `world/ray_builder.gd`, `shaders/bvh_*` | Rays of our own (menu row "Illuminazione a raggi", off at first, and the reflections' "Ray tracing"): gives houses, roads, ground and trees near the camera to the card a second time, as search trees that compute shaders build and search (`shaders/rt_trace.glslinc`). No ray tracing units, no Vulkan needed |
| `world/ray_light.gd`, `shaders/rt_light*.glsl` | The light thrown about: one bounce for every second pixel each way, mixed over pictures and neighbours; as path tracing for every pixel with three bounces, which gets cleaner for as long as the camera stands still |
| `world/reflection_effect.gd`, `shaders/rt_reflections.glsl` | Traced mirrors on smooth surfaces |
| `world/shader_warmup.gd` | Draws one thing with every shader before the map loads: a new shader must be in its list |
| `world/night_lights.gd` | Street lamps (a fixed number of real lights near the car, bright points beyond) and headlights |
| `traffic/traffic_glow.gd` | At night: the glow of the lit traffic lights, and the red and green that they and waiting cars' brake lights throw on the road |
| `world/far_lights.gd`, `world/night_points.bin` | Lights of far villages at night, points made from the register of buildings by `godot/export/night_points.py` |
| `shaders/fog_banks.gdshader` | Banks of volumetric fog near the ground (option `mist`, with the engine's own fog, set by `daylight.gd`) |
| `shaders/water.gdshader` | Lakes and rivers: depth, mirror, waves |
| `car/` | Ray suspension with six rays a wheel, brush tyres with a relaxation length, small bumps by ground type, engine with turbo lag, clutch, gearbox, stability control, gamepad vibration (`rumble.gd`), and `car_body.gd`, which shows the model. The numbers of the three cars are in `car_spec.gd` |
| `people/person.gd`, `shaders/person.gdshader`, `people/models/` | One figure: walk, run, gestures, face and the wind in its clothes, all worked out, no recorded movement. The models come from [`../people`](../people/README.md) |
| `people/people.gd`, `people/said.gd`, `people/lines.json` | The people on the street: where they stand and walk, what they do when the player honks, comes too close, stops or walks up, their talk and its subtitles. The lines are written in `../people/script.py`; recordings `<id>.mp3` go into the folder `voci`. Menu row "Gente per strada" (`Driving`, `people`); `--people=0`: nobody |
| `garage/foot.gd` | The player on foot: walks, runs, jumps, climbs steps up to 0.36 m; its own camera with three views |
| `world/casters.gd` | Which things throw a shadow: nothing that lies on the ground, small things only near the car. `--casters=all`: everything, as before |
| `world/near_solids.gd` | Collision of trees, lamps, rails and rocks round the car; bins, chairs and the like can be thrown about |
| `world/destruction.gd`, `breaking.gd`, `rails.gd`, `rubble.gd`, `mesh_cut.gd`, `mesh_file.gd` | What the car breaks, all at run time, nothing in the zone packs. Every step looks a little ahead and breaks a thing before the physics touches it, if the car's energy is enough; what that takes is taken from the car (`Destruction.strike`). Houses: a hole cut into meshes and collision, a room behind it. Trees and poles: `breaking.gd`. Guard rails: a beam that bends, holds and parts (`rails.gd`; layer `Car.RAILS`). At most 110 loose pieces move. Damage is kept for the drive, also when a tile is let go. Signal `broke(what, at, lost)`; switch: "Distruzione" in the driving options |
| `traffic/traffic.gd` | The traffic of the AI cars. `ticino.net` holds the lanes, junctions, lights, customs and flows of all Ticino in one file (`godot/export/traffic_net.py` makes it from the level's `ai/roads.json` and `ai/signals.json`; the feet of the traffic lights come from `godot/export/light_feet.json`, which `light_feet.py` measures on the finished zones: run it first when roads, pavements or islands changed), so the zone packs know nothing of it. `traffic_sim.gd` steps up to 1,200 cars ten times a second in a thread of its own; one draw for each kind and level of detail, and `shaders/traffic.gdshader` moves them between two steps (`traffic_t`). Amount: "Traffico" in the driving options; it follows the hour, and a race has an empty road |
| `world/draw_ahead.gd` | Draws what is seen only later (vehicles, dust and pieces of a house) tiny in the first 20 pictures, so that the graphics card prepares it behind the loading screen |
| `traffic/traffic_bodies.gd` | The 24 nearest have a body that goes along. Just before something touches one, the physics takes it over with its mass and speed; it gets dents, the others stop behind it; after a light push it drives on |
| `traffic/models.bin`, `plates.png`, `liveries.webp` | Eleven vehicles, three levels of detail each, written by `godot/cars/traffic/make_traffic.py`: from the `<kind>.glb` beside it (made in Blender by `build.py`), or of curves where there is none (all ours, no brand). The signs of the number plates: `make_plates.py`; the numbers are made up in the shader. Police cars and buses have a livery instead of a paint (numbers 16 and more): `make_liveries.py` draws five views in metres, the shader lays them on by the direction of the face. The white and green coach drives only in the Blenio valley (`TrafficKinds.BLENIO`), the yellow buses elsewhere. Police drives like everybody else |
| `audio/sound.gd` | Autoload `Sound`: volumes (kept in `user://sound.cfg`), buses, menu sounds, `Sound.hour` (birds or crickets) |
| `audio/car_sound.gd`, `audio/world_sound.gd` | What is heard of the car, and round it: woods, towns, water, mountains, tunnels, from what the map has loaded |
| `audio/blow_sound.gd` | Crashes and what breaks: each blow is several recordings at once (the body, its weight, the thing hit, the break, what falls afterwards), by force and material; 16 voices at most. It listens to `Destruction.broke`. Its bus `Urti` pushes engine and ambience back for a moment |
| `audio/make_blows.py` | Lays those sounds together from real recordings (`source/fetch_blows.py`, draft release `godot-recordings-blows`): the list of layers, and the loudness of each kind |
| `audio/make_sounds.py`, `audio/recordings.py` | Cut every other sound file out of free recordings (needs numpy and ffmpeg): the list of what comes from where, and the tools |
| `audio/radio.gd`, `audio/radio/` | Autoload `Radio`: the car radio. `songs.json`: stations and songs with licence and source of each; `programme.json`: all that is said between them. K changes the station (after the last one off), J the song. `Radio.run(on)` each picture, `Radio.duck(true/false)` while somebody else speaks. `make_script.py` writes the sheet for ElevenLabs, `docs/radio_script.md`. `--radio=0`: none |
| `audio/voices.gd` | Autoload `Voices`: recorded lines by their id, from `voci` beside the exe, `user://voci` or `audio/voices` (`--voices=<folder>`), read by a thread of its own; how long a subtitle stands in for a line that has no file yet |
| `bin/engine_sim.*` | The engine's sound, simulated while you drive: GDExtension made from `godot/engine_sim` (firing-order, MIT). The `.dll` must lie beside the exe; the Windows export puts it there |
| `audio/CREDITS.md`, `audio/source/` | Authors and licences; `fetch.py` downloads the recordings on GitHub (`godot_sounds.yml`) into the draft release `godot-recordings` |
| `tools/pack_textures.gd` | The textures all zones share, in packs of their own (`build_pack.gd --textures-apart`) |
| `car/models/`, `car/car_materials.gd` | The cars' models, made by the scripts in `godot/cars` (ours, no brand, no foreign textures): never edit them by hand. Part names are those of the damage; every material name is a row of the table in `car_materials.gd`. The normal maps hold what the triangles leave out of the true surface, so keep their scale. `tests/car_look.tscn`, `tests/car_place.tscn` and `tests/offroad_look.tscn` take pictures |
| `car/car_damage.gd`, `car/car_cage.gd`, `shaders/car_bent*` | Damage: a cage of 9 x 6 x 17 points round the car takes the blows and bends every mesh in the vertex shader; parts with known names (`bonnet`, `door_fl`, `headlight_l`...: `PARTS`, `LAMPS`, `PANES`) get loose, fall off or break; steering, tyres and engine suffer. `Car.struck` tells what was hit, `Car.give_back()` is for things that break. A reset repairs all |
| `car/driving.gd` | The player's choices for gearbox, clutch, each aid and the drift mode (autoload `Driving`, saved in `user://driving.cfg`). `Driving.apply(car)` puts them on a car |
| `ui/game_menu.gd` | The menu, at the start and in a pause; mouse, keyboard and gamepad. Its pages are made from the autoloads: `Controls.ACTIONS`, `Settings.OPTIONS`, and `Sound.VOLUMES`, `Graphics.OPTIONS` and `Driving.OPTIONS` (gearbox and assists; a 4th entry of a row is its explanation) when there. `Graphics.ENVIRONMENT` lists what goes on the page "Ambiente" instead of "Video" |
| `ui/cars_page.gd` | The page "Auto": a card for each car of `CarSpec.all()` and the colours. The preview is the car itself, in the place behind the menu, so it shows whatever body it has (`CarBody.fit(spec)`, when there, gives each car its own); drag or right stick to turn. The choice is kept in `user://settings.cfg` |
| `ui/intro.gd` | The video at the start: `ui/brand/intro.ogv` (Ogg Theora), only when the file is there; any key skips it, the map loads under it. `--intro=<file.ogv>` tries another one, `--intro=0` none; it can be turned off in the menu. It begins on plain paper, as the boot picture, and ends on the sheet of all Ticino as the loading screen draws it, which therefore waits with the place until the video is over (`LoadingScreen.hold`) |
| `ui/loading_screen.gd` | At the start and when a place is chosen, never while driving. The 3D picture is off meanwhile. A map sheet: the whole canton until the place is known, then the place; the scale bar fills up |
| `ui/map_sheet.gd`, `shaders/map_sheet.gdshader` | That map, drawn while loading from the zones' own terrain, the traffic's roads and the places; no picture of a map is in the game |
| `ui/ui_theme.gd`, `ui/sign_plate.gd`, `ui/neat_line.gd` | The look: `UiTheme.sheet()` (paper, ink, hiking-sign yellow) for menu and loading, `UiTheme.make()` (dark) over the moving picture. `UiTheme.label` with PAPER or MUTED takes the theme's own colour |
| `ui/credits.gd` | The credits page. Godot's licence and the font's must stay in it: Godot's own boot picture is off |
| `tools/make_logo.py` | Draws `ui/brand/` (sign, icon) |
| `air/jet.gd` | The fighter: takes the car's place (`Car.wings`), hands, views, start at Lugano-Agno, crash and restart in the air, end of the map |
| `air/flight.gd` | How it flies: the stick asks for a pull or a bank, never for a rudder angle, so it cannot spin; the assist comes back to level flight, pulls up before the ground and flares by itself. Wheels on three rays |
| `air/jet_body.gd`, `air/models/`, `air/jet_materials.gd` | The model, made by [`../jet`](../jet/README.md), and what moves on it |
| `air/jet_gun.gd` | The cannon: 14 explosive rounds a second where the nose points, tracers, flash; the map and the cars of the traffic far ahead are made ready at the place aimed at (`World.aim`, `Traffic.everyone`) |
| `world/explosions.gd` | `game.explosions.blow(at, radius, force, normal)`, for everybody: fire, smoke, light, sound (a far one later), soot; `TrafficBodies.blow` throws cars, which go up and burn; `Destruction.explode` breaks what stands there |
| `air/jet_hud.gd`, `air/jet_sound.gd`, `air/jet_trail.gd`, `air/jet_blast.gd`, `shaders/jet_*` | Numbers and pilot's lines, sounds, smoke and vapour, the fire of a crash |
| `bike/bike_ride.gd`, `garage/gekko.gd` and six more | The motorbikes: keys (weight back and forward, help on and off), views, falling off, getting up again |
| `bike/bike_mover.gd`, `bike/bike_tyre.gd` | How a motorbike moves: two round tyres, springs, gyroscopes, a rider who steers the other way to lean, shifts the weight and holds the balance with a limited force. Wheelies, stoppies, slides and falls come out of it |
| `bike/bike_spec.gd` | The numbers of the seven bikes |
| `bike/bike_rider.gd`, `bike/bike_body.gd`, `bike/models/`, `bike/bike_materials.gd` | The rider (arms and legs follow the bars and pegs; thrown off, eleven bodies with joints), the models, made by [`../bikes`](../bikes/README.md) |
| `tank/tank.gd`, `garage/carro_armato.gd` | The tank: keys, three views (behind, hatch, the gunner's sight), its smoke. It drives the game's own body, so `Destruction` sees 56 t with the speed of it and needs nothing new |
| `tank/tank_mover.gd` | How it moves: fourteen sprung wheels, two tracks that bite and slide, a steering gear, turns on the spot, climbs steps of 0.9 m |
| `tank/tank_gun.gd`, `tank/tank_smoke.gd`, `tank/tank_hud.gd` | Turret and gun follow the view at their own pace, one shell at a time with its fall and the recoil; muzzle flash and dust; the sight |
| `tank/tank_crush.gd` | Cars of the traffic are driven flat (`TrafficModels._press`), higher vehicles are pushed |
| `tank/tank_body.gd`, `tank/tank_sound.gd`, `tank/models/` | The model (made by [`../tank`](../tank/README.md)), its links laid round the wheels, its sounds |
| `boat/boat.gd`, `garage/barca_*.gd`, `garage/motoscafo_*.gd` | The boats: start at the nearest mooring (`boat/moorings.gd`), hands, views, sounds, getting out at the shore |
| `boat/boat_physics.gd`, `boat/boat_kind.gd`, `boat/boat_lines.gd` | How a boat swims: the hull in strips, each with buoyancy, planing lift and drag from its own piece of water; engine and propeller |
| `boat/lake.gd` | Where the water is and how high its waves are at this moment: the one source for physics and picture |
| `boat/lake_waves.gd`, `shaders/water.gdshader` (`patch_on`) | A net of real waves, 640 m wide, in place of the flat lake round the boat (shader global `lake_patch`) |
| `boat/boat_wake.gd`, `shaders/wake.glsl` | The boat's own waves and foam, worked out on the card (Tessendorf's iWave, 512 x 512 cells of 0.5 m) |
| `boat/boat_body.gd`, `boat/boat_spray.gd`, `boat/boat_hud.gd`, `shaders/spray`, `boat_flag` | The model ([`../boats`](../boats/README.md)) with lamps and flag, water in the air, the numbers |
| `race/races.json` | The hill climbs and rally stages, the very ones of BeamNG: made by `python -m shared.races` out of the missions in `beamng/`, never by hand |
| `race/time_trial.gd` | One race: lights, clock (it counts physics steps), gates, splits, back to the last checkpoint for 5 s, the starts one drives past |
| `race/race_book.gd` | Which races can be driven with the zones installed, medals, the five best runs of each (`user://races/times.json`) |
| `race/race_ghost.gd`, `shaders/ghost.gdshader` | The best run again as a see-through car, kept in `user://races/<id>.ghost`, ten places a second |
| `race/race_gate.gd` | Arch of start and finish, flags of a checkpoint; they look for the walls beside the road and collide with nothing |
| `race/race_panel.gd`, `race/race_draw.gd`, `race/race_page.gd` | Clock, gap, climb and next bend while driving; the result; the page in the menu |
| `ui/map/ticino_map.gd` | The map's data, loaded once on a worker thread; `TicinoMap.sheet(centre, px, metres a pixel)` is a piece of it as a texture (loading screen) |
| `ui/map/map_page.gd`, `map_style.gd` | The map over the whole screen, in the menu's layer (`GameMenu.open_map`): mouse, keys, gamepad, search, the signpost that takes one there |
| `world/home_lights.gd`, `world/home_windows.gd`, `shaders/home_light.gdshaderinc` | Lit windows at night: share by the hour, where the windows lie in the atlases, the room behind the pane |
| `world/horizon.gd` | The line of the mountains round the camera, from `world/horizon.bin` (`tools/make_horizon.gd`): whether the sun stands behind one (haze), and what a lake mirrors beyond the screen |
| `ui/map/map_tiles.gd` | The printed map in squares out of `.tmap` files: `ui/map/overview.tmap` is in the game, `ticino.tmap` with every scale (866 MB) lies in `zones` beside the packs (without it the roads and village names are drawn from 10 m a pixel on). Made by [`../export/map/fetch_swisstopo.py`](../export/map/fetch_swisstopo.py) where swisstopo can be reached |
| `ui/map/map_roads.gd`, `roads.bin` | Every road with its name; `nearest()` is used by the R key, the map and the minimap. Made by `../export/map/roads.py`: again when the level's roads change |
| `ui/map/map_places.gd`, `places.bin` | Addresses and names, and the search. Made by `../export/map/places.py` |
| `ui/map/minimap.gd`, `map_ground.gd`, `shaders/mini_*.gdshader` | The minimap at the bottom left (option "Minimappa"), a relief model from above: ground out of the zones' terrain, roads, houses in the colours of their roofs, the road's name, its speed limit, above 650 m the altitude. A tile of 384 m at a time is made on a worker, a frame only moves it. `roofs.bin` by [`../export/map/roofs.py`](../export/map/roofs.py), `ground.bin` (lakes, the whole map at 24 m a pixel for the jet) by [`../export/map/ground.py`](../export/map/ground.py): both again when the level changes. The climb of a race stands above it |
| `tools/build_pack.gd` | Exported zone to Godot resources and `.pck`; stops at a material without a licence or from BeamNG |
| `tools/make_synth.py` | A small made-up zone, to work without the map |

New vehicles (cars, boats, motorbikes, on foot) and getting in and out: [garage/README.md](garage/README.md).

## Tests

```
xvfb-run godot --path godot/game res://tests/sky_mean.tscn    # the light of the baked sky on level ground by the hour
godot --path godot/game res://tests/rays_show.tscn -- --packages=<f> --spawn=35,16,258,274.5,-280.5,48 --size=2560x1440   # to look at: Lugano without and with rays, the fps in the picture, a minute and a half
xvfb-run godot --path godot/game res://tests/rays_test.tscn   # our search trees for rays against a search through all triangles; must say WRONG: 0
godot --headless --fixed-fps 120 --path godot/game --script res://tests/flat_test.gd -- --car=0      # a car (0, 1, 2, or a file of garage/: fuoristrada) on a plane
godot --headless --fixed-fps 120 --path godot/game --script res://tests/bank_test.gd -- --car=fuoristrada  # a car of the garage up a bank of 2 m
godot --headless --fixed-fps 120 --path godot/game res://tests/jet_test.tscn -- --packages=<f> --spawn=agno   # the fighter (needs ti_0_0); --only=start, turn, crash, land, car, gun (with --traffic=1)
godot --headless --max-fps 100 --path godot/game res://tests/jet_test.tscn -- --packages=<f> --spawn=agno --only=house   # its cannon at houses 300 to 1,500 m away, with the times; run it alone
godot --headless --max-fps 100 --path godot/game res://tests/jet_test.tscn -- --packages=<f> --spawn=agno --only=fast   # does the map keep up at 900 km/h
godot --headless --fixed-fps 120 --path godot/game res://tests/garage_test.tscn -- --packages=<f> --spawn=agno --traffic=1   # every vehicle fits its sizes; getting out, in, from one into another
godot --headless --fixed-fps 60 --path godot/game res://tests/people_test.tscn -- --packages=<f> --spawn=magliaso_paese --people=1   # the people: appear, walk, horn, dodge, hit, talk; the player on foot: step, jump
godot --headless --fixed-fps 60 --path godot/game res://tests/people_cost.tscn -- --packages=<f> --spawn=magliaso_paese --people=1   # what they cost on the processor; run it alone
godot --path godot/game res://tests/people_look.tscn -- --packages=<f> --spawn=magliaso_paese --people=1 --out=<folder>               # pictures of them (a graphics card; without one some minutes each)
xvfb-run godot --fixed-fps 30 --path godot/game res://tests/jet_look.tscn -- --packages=<f> --spawn=agno --list="runway;air,350,140"   # pictures of it; shoot=350: at a car of the traffic
godot --headless --fixed-fps 120 --path godot/game --script res://tests/bike_test.gd -- --bike=0 --only=sprint,wheelie   # a motorbike (0 to 6) on a plane; --trace=1, --history=1 (the two seconds before each fall)
godot --headless --fixed-fps 120 --path godot/game res://tests/bike_ride_test.tscn -- --packages=<f> --spawn=magliaso --bike=Gekko   # on it, falling, up again, off (needs ti_0_0)
godot --headless --path godot/game --script res://tests/bike_sound_test.gd                                    # every bike's engine
xvfb-run godot --fixed-fps 120 --path godot/game res://tests/bike_look.tscn -- --bike=Gekko --out=<folder> --only=side,bend,wheelie   # pictures, no map
godot --headless --fixed-fps 120 --path godot/game res://tests/tank_test.tscn -- --only=sprint,pivot,wall   # the tank on a plane, no map, seconds; --trace=1
xvfb-run godot --fixed-fps 60 --path godot/game res://tests/tank_look.tscn -- --out=<folder>   # pictures of it, no map, 30 s
godot --headless --fixed-fps 60 --path godot/game res://tests/tank_ride_test.tscn -- --packages=<f> --spawn=magliaso_paese --traffic=4 --do=board,house,shoot,car,out   # into a house, a shell, over a car (ti_0_0); with a window --out=<folder>
godot --headless --fixed-fps 120 --path godot/game res://tests/boat_pool.tscn                               # the boats' physics on an endless lake, no map
godot --headless --fixed-fps 120 --path godot/game res://tests/boat_test.tscn -- --packages=<f> --spawn=agno   # the boats in the game (needs ti_0_0); --boat=pesca
xvfb-run godot --fixed-fps 30 --path godot/game res://tests/boat_water.tscn -- --out=<folder> --list="chase,classica,secs=8/back=8.5/up=2.8"   # waves, wake, spray without the map, 30 s a picture; --wake=1
godot --fixed-fps 30 --path godot/game res://tests/boat_look.tscn -- --packages=<f> --spawn=agno --out=<folder> --list="run,classica,secs=7"   # pictures on the real lake: needs a real card
godot --headless --fixed-fps 120 --path godot/game --script res://tests/drift_test.gd -- --part=gears  # gearbox, clutch, aids; --part=drift: the drift mode
xvfb-run godot --fixed-fps 60 --path godot/game res://tests/driving_test.tscn -- --packages=<f>          # the keys of all that in the game
godot --headless --fixed-fps 120 --path godot/game res://tests/damage_test.tscn                        # blows, no map; with xvfb-run --out=<folder> --stub=1: pictures
xvfb-run godot --resolution 160x90 --path godot/game res://tests/first_blow_test.tscn                     # the first blow must not hold the picture; empty shader caches: see the file
godot --headless --fixed-fps 120 --path godot/game res://tests/drive_test.tscn -- --packages=<f>     # drives by itself
godot --headless --fixed-fps 60 --path godot/game res://tests/solids_test.tscn -- --packages=<f>     # tree, lamp, bin
godot --headless --fixed-fps 60 --path godot/game res://tests/destruction_test.tscn -- --packages=<f> --spawn=magliaso_paese --what=house --kmh=70   # also rail, tree, light, sign, hedge, wall; --again=1: leaves and comes back; with a window --out=<folder>: pictures
godot --headless --path godot/game res://tests/slow_watch_test.tscn -- --packages=<f> --spawn=magliaso_paese   # the line in the log when the game is slow
godot --headless --path godot/game res://tests/chunk_range_test.tscn -- --packages=<f> --spawn=lugano_lungolago --quality=3   # repeated things are on the card only near where they are drawn
godot --headless --path godot/game res://tests/card_lost_test.tscn   # a reset graphics card ends the game
godot --headless --path godot/game res://tests/card_limit_test.tscn -- --packages=<f> --spawn=lugano_lungolago --quality=3   # stays below the memory of the card; --card_mb=8192 in the game: as if the card had so much
godot --headless --path godot/game --fixed-fps 120 res://tests/hanging_test.tscn -- --packages=<f> --spawn=magliaso_paese   # no rubble on floors that were blown away
godot --headless --path godot/game --script res://tests/mesh_file_test.gd -- <pack> <pack>          # our reader of packed meshes against Godot's
godot --headless --path godot/game res://tests/radio_test.tscn                                          # songs, talk, subtitles, a dropped-in recording; 30 s
godot --headless --path godot/game res://tests/sound_test.tscn -- --car=0 --out=<wav>                # records a drive, 32 s
godot --headless --path godot/game res://tests/blow_test.tscn -- --out=<wav>                         # the same row of blows and breaks, 45 s
xvfb-run godot --path godot/game res://tests/around_test.tscn -- --packages=<f>                    # what the ambience finds
xvfb-run godot --path godot/game res://tests/jump_test.tscn -- --packages=<f>                        # loading never hangs
godot --headless --max-fps 60 --path godot/game res://tests/grass_leap_test.tscn -- --packages=<f> --spawn=magliaso_paese --metres=1300   # away and back again, no script error
godot --headless --max-fps 100 --path godot/game --script res://tests/frame_cost.gd -- --packages=<f> --spawn=lugano_lungolago   # which script takes how long while driving
godot --headless --max-fps 60 --path godot/game res://tests/fast_test.tscn -- --packages=<f> --carry=1 --least=16   # the map in time at 400 km/h
#   in central Lugano at town speed: --least=8 --kmh=90 --metres=1400 --box=33,14,37,18 --slow=14
godot --headless --path godot/game res://tests/view_count.tscn -- --packages=<f> --spawn=lugano --tile=36,16 --at=76,274,-221   # triangles and draws at a place, by kind
godot --headless --fixed-fps 60 --path godot/game res://tests/far_test.tscn -- --packages=<f>        # no holes in the far view
xvfb-run godot --path godot/game res://tests/flicker.tscn -- --packages=<f> --step=0.002                # pixels that flicker; --order
godot --headless --path godot/game res://tests/holes_test.tscn -- --packages=<f>                     # collision of tiles with holes
xvfb-run godot --rendering-method gl_compatibility --fixed-fps 60 --path godot/game res://tests/free_camera_test.tscn -- --packages=<f> --spawn=magliaso_paese --photos=<folder>   # the free camera (ti_0_0)
godot --headless --fixed-fps 60 --path godot/game res://tests/tunnel_test.tscn -- --packages=<f>     # drives in tunnels deep under a mountain (zone ti_1_m1): nobody has "fallen" there
xvfb-run godot --rendering-method gl_compatibility --fixed-fps 60 --path godot/game res://tests/look_around_test.tscn -- --packages=<f> --spawn=magliaso_paese --jet=1   # mouse and right stick move the view; without the rendering method and with --out=<folder>: pictures
godot --headless --path godot/game res://tests/map_data_test.tscn                                       # search, nearest road, way to the door; no map packs
godot --headless --max-fps 60 --path godot/game res://tests/map_test.tscn -- --packages=<f> --spawn=magliaso_paese   # the map in the game: type, go there, R, click
godot --headless --max-fps 120 --path godot/game res://tests/map_play.tscn -- --packages=<f> --part=rescue --spawn=paradiso --traffic=0   # R from meadows, slopes, upside down; with a card --part=fps, pictures (its header)
xvfb-run godot --rendering-method gl_compatibility --resolution 1600x900 --path godot/game res://tests/map_look.tscn -- --out=<folder> --dirs=<folder of ticino.tmap>   # its pictures, seconds; the minimap's ground with --terrain=<folder of <column>_<row>.res out of a pack's terrain/>, --list= leaves the large map out
godot --headless --path godot/game res://tests/controls_test.tscn                                       # files of keys saved by older versions, no map, 5 s
godot --headless --path godot/game res://tests/menu_test.tscn -- --packages=<f>                      # menu and controls (needs Magliaso); --radio=1: the radio too
xvfb-run godot --path godot/game res://tests/menu_look.tscn -- --out=<folder> --behind=<picture>         # every page of the menu in seconds, no map loaded
xvfb-run godot --path godot/game res://tests/sheet_look.tscn -- --packages=<f> --spawn=<name> --out=<folder>   # the loading screen, no map loaded
xvfb-run godot --path godot/game res://tests/intro_test.tscn -- --packages=<f> --intro=<v.ogv> --mode=play   # the video at the start; also --mode=skip, and --mode=none --intro=0
godot --path godot/game --disable-vsync res://tests/bench.tscn -- --packages=<f> --spawn=x --road=<j>  # speed on a recorded road, pictures, flicker (its header)
godot --path godot/game --disable-vsync res://tests/jet_tour.tscn -- --packages=<f> --spawn=agno --traffic=1  # the jet flies by itself: Agno, low rounds over Lugano, full power, landing; fps and card memory of each part (its header; --car=1: the car there)
xvfb-run godot --path godot/game res://tests/rails_look.tscn -- --out=<folder>                         # guard rails and railings alone
godot --headless --path godot/game res://tests/rails_join_test.tscn                                    # the pieces of a guard rail meet end to end
xvfb-run godot --path godot/game res://tests/far_wood_look.tscn -- --packages=<f> --out=<folder> "--list=air,27,47,100,1786,-200,25,-24,68"   # the map from any height without car and menu, 1 minute; triangles and draws
xvfb-run godot --path godot/game res://tests/far_wood_look.tscn -- --packages=<f> --out=<folder> --grass=3 --watch=<file> "--list=pass,76,160,273.6,2061.2,-31,-42,-5,62,10"   # mountains with their grass (ti_3_7); stays open and draws again with changed shaders
xvfb-run godot --path godot/game res://tests/tree_gallery.tscn -- --out=<folder>                       # every tree from several distances
xvfb-run godot --fixed-fps 30 --path godot/game res://tests/effects.tscn -- --packages=<f> --spawn=magliaso --list="slide,60,1,ASPHALT"   # pictures while driving: blur, smoke, dust, spray
godot --headless --fixed-fps 120 --path godot/game res://tests/exhaust_look.tscn -- --drive=1 --car=1   # bangs and tyre marks, no map; with xvfb-run, --out=<folder> and without --drive: pictures, --hour=22 at night
xvfb-run godot --path godot/game res://tests/shaders_test.tscn 2>&1 | grep -E "SHADER ERROR|drawn"    # every variant of every shader compiles; after each change of a .gdshaderinc
xvfb-run godot --path godot/game res://tests/light_grid.tscn -- --packages=<f> --tile=36,16 --out=<folder>   # the grid of indirect light alone, no picture of the map: times, numbers; 20 s
xvfb-run godot --path godot/game res://tests/graphics_test.tscn -- --packages=<f> --spawn=magliaso     # every graphics setting, picture of the page
xvfb-run godot --path godot/game res://tests/cars_test.tscn -- --packages=<f> --out=<folder>         # car, colour, gearbox and assists in the menu
xvfb-run godot --path godot/game res://tests/start_test.tscn -- --packages=<f> --out=<folder>        # start, menu, a place, with pictures
xvfb-run godot --path godot/game res://tests/shots.tscn -- --packages=<f> --spawn=magliaso --tag=x   # pictures
xvfb-run godot --path godot/game res://tests/look.tscn -- --packages=<f> --spawn=magliaso "--list=day;hour=20.7/evening;hour=23/night"
godot --headless --fixed-fps 120 --path godot/game res://tests/race_test.tscn -- --packages=<f> --race=105 --times=<empty folder> --runs=2 --recover=1   # a car drives a race
xvfb-run godot --path godot/game res://tests/look.tscn -- --packages=<f> --spawn=carabietta --place=27,5,297.65,532.6,-75.1,164 --list="a/cam=297.29,532.95,-65.86,-14,1,65"   # any place: tile, position, yaw
# --more=<file>: the game stays, and every list written to that file is drawn as soon as it is there (an empty one ends it); in a list
#   shaders=<folder with | for /> takes world.gdshaderinc and house.gdshaderinc of that folder: a look is tried in 1 minute, not 6
xvfb-run godot --path godot/game res://tests/look.tscn -- --packages=<f> --spawn=lugano --place=35,16,255,277,-262,80 --reach=500 --more=/tmp/more "--list=hour=12/now/cam=269.14,276.30,-286.98,120.64,-7.38,61.9"   # the Pensilina in Lugano, michi's target view
xvfb-run godot --path godot/game res://tests/sky.tscn -- "--list=weather=1/cam=0,18,75;hour=20.5"     # the sky alone, no map
xvfb-run godot --path godot/game --fixed-fps 30 res://tests/rain.tscn -- --mute=1 "--list=weather=5/eye=0;weather=6/eye=2/kmh=60"   # rain on a street of boxes, no map, about 1 min; --bolt=1 a flash that stays
godot --headless --fixed-fps 60 --path godot/game res://tests/storm_test.tscn -- --packages=<f> --spawn=carabietta   # a storm in the whole game, 15 s
xvfb-run godot --path godot/game res://tests/night.tscn -- "--list=mist=1;mist=2/tone=2;mist=3/hour=7"     # lamps and fog on a road of boxes, no map
xvfb-run godot --path godot/game --fixed-fps 30 res://tests/race_look.tscn -- --packages=<f> --race=101 --times=<folder> --menu=1 --at=280,1650      # its pictures
godot --headless --path godot/game --script res://tests/traffic_sim_test.gd -- --at=-690,-2700 --hour=17.5 --amount=3 --seconds=120   # the traffic alone: cost, overlaps, customs
godot --headless --fixed-fps 60 --path godot/game res://tests/traffic_test.tscn -- --packages=<f> --hit=1   # in the game, with two hits; xvfb-run and --out=<folder>: pictures; --eye=x,y,z;... --to=x,y,z;...: from there
godot --headless --path godot/game --script res://tests/traffic_sim_test.gd -- --at=3540,700 --lights=1 --seconds=300   # who passes the traffic lights, and on which lamp
xvfb-run godot --path godot/game res://tests/traffic_look.tscn -- --out=<folder>                     # the eleven vehicles, no map
xvfb-run godot --path godot/game res://tests/race_spot.tscn -- --packages=<f> --race=001 --at=1253 --times=<folder> --out=<folder>   # what is in the way there
```
