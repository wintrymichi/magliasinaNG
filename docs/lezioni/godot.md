# Godot port: lessons

## Exporter (`godot/export/`)

- Magliaso village lies on the border of two zones: the core of `ti_0_0` starts at y = -891, the village is at about (1474, -901). A square
  kilometre round it needs `ti_0_0` and `ti_0_m1`.
- Axes, winding, texture v and the conjugate `q` of the tile files were proved with a lettered box (`testcube.py`) drawn by Godot 4.8 from two
  sides, unrotated and with a known double rotation. Nothing has to be flipped: a `.cdae` already has clockwise triangles and v = 0 at the top.
- A trees.json yaw may carry +1080 (`fartrees.SINGLE_YAW`, a tree that stands alone): the same turn, but not a value to store.
- `WaterBlock` positions are the middle of the block, not its corner.
- `scipy` is needed only by the check; the drawn shapes and the collision cells come from different code, so their agreement is a real test
  (98.6 % of the road corners within 2 cm; the cells are rounded to 1 cm).
- Godot renders in the cloud with `apt-get update && apt-get install mesa-vulkan-drivers` (lavapipe) under `xvfb-run`, Forward+ included. Without
  the `update` the package is not found. Good for pictures, not for FPS.
- A Godot branch starts from `ticino`: when the remote branch already exists on `main`, the first push is compared with `main` and would start the
  release and zone workflows. The last commit of that push needs `[skip ci]`.
- 31.12.2026: a push whose head was a merge commit without it (`git merge --no-edit` after the commit that had it) started five workflows.
  `zone_build.yml` ran 92 minutes and wrote into the draft `ticino-zones-v39` of the other project: three zone zips replaced, two lost (`--clobber`
  deletes the old file first). Merge with `-m "... [skip ci]"`, look at `actions/runs?branch=` after every push, and keep a pre-push hook that refuses
  a head commit without `[skip ci]` (hooks are not in git: make it again in a new clone).
- The level's normal maps are BC5: the third channel reads as 0 and must be made again (`materials.normal`). They are OpenGL (green up) already.
- Mesh names once held the `+` of the shape names; `shared/assets/check.py` refuses it, so `mesh_id` drops it.
- A package of one tile (Airolo) shows windows without their house at its edge. Likely cause, not proved: the walls belong to a neighbour tile.
- The level's asphalt has a mean of about sRGB 150 on purpose: a road that looks white means the light of the scene is too strong.
- A zone is exactly 20 x 20 tiles and no tile, ID or collision cell is in two zones. The last row and column of its terrain are the neighbours'
  first ones: without their blocks (`fetch_zone.py`) the edge repeats itself and the joint is not exact.
- Drawing the pictures one after another took most of the time of a zone; several workers at the end brought ti_0_0 (400 tiles) to 2.5 minutes.
- Every overlay of a road needs a `decal_order` of its own: with one number for all, the order they blend in changes from frame to frame and the
  road flickers. Glass and water are see-through too, but must stay 0.
- A release also holds `<zip>.<size>.mngpatch` files: look for names that end in `.zip`, not only for the start of the name.
- The project folder refuses files over about 500 MB ("File too large"): split them.
- The `.pck` of ti_1_0 (Lugano) is 2.12 GB, just under the 2 GiB GitHub takes for one release file.
- Rounding the floats of the meshes (`tdm.STEPS`) made the `.pck` of ti_0_0 only 2 % smaller (1.34 to 1.31 GB).
- `shared/assets/make.py` draws with the pipeline's modules and so needs `pyproj` too: the first run of the GitHub job stopped there.
- The first run over the whole canton found two errors in zones at the end of the map: the corner a tile shares with three others got another
  height in each when the zone beyond was missing (`Source.terrain`), and `check_package.py` could not take a zone without collision.
- `check_package.py` stopped seven mountain zones (2 to 3 % of the collision corners not on anything drawn). Almost all were the foot of the vertical
  sides, 0.5 m high, that roads have in the collision only: they are recognised now, and 99.9 % of the corners lie on what is drawn.
- Beyond the end of the map there are ground blocks in no zone's core, each in the zip of one zone only. Its neighbours did not see them: 19 of 5016
  tiles differed across a joint in their last row, 1.5 m at the outer end of the map. `fetch_zone.py` asks every zone beside such a block now;
  the packages of 30.12.2026 still have the old rows.
- `ti_0_0`, `ti_0_m1`, `ti_m1_0` and `ti_1_0` are to be exported again when their rebuilt sources are ready.

## Licences and free assets (`shared/asset_map.json`, `shared/assets/`)

- **The first push of a branch cut from `ticino` can start about 17 workflows** (release.yml, zone_build.yml, swap_buildings.yml...): when the remote branch still
  stands on main, the push contains every file that differs between main and ticino. End the first push with a commit that has `[skip ci]`.
- Magliaso stands at about (1474, -901) and the core of ti_0_0 starts at y = -891: 1 km² there needs ti_0_0 **and** ti_0_m1.
- Of the 992 materials of the two zones, 43 use a file of the game: 30 wholly, 13 only through a detail map (keep our texture, drop the map).
- `baseColorFactor` in BeamNG is linear, `color` in `materials.json` is sRGB: convert, or the asphalt gets too dark.
- polyhaven.com and ambientcg.com are blocked in the cloud container (403). `godot_assets.yml` fetches what `shared/assets/fetch.json` names into the DRAFT
  release `godot-free-assets` (michi's yes, 2026-12-30); `python shared/assets/fetch.py --release DIR` brings the files here, checked by sha256.
- The trees of Poly Haven have 300 thousand to 17 million triangles: no use for a forest of a hundred thousand. We draw ours and take their bark.
- Leaf cards on one two-sided material went black at the edge of the crown: the engine turns the normal of a back face round. Two cards
  back to back with the same normals, culling on (`Part.card(both=True)`). Grass cards showed a line above the blades: the texture repeats, keep v off 0.
- The base (`ticino_base_1.zip`) holds every material and texture of all 87 zones: one pass over it clears the whole canton (6,417 materials,
  149 with a file of the game, 4,938 textures of ours). The game's shapes are only in the tile files: read those out of the zone zips with range requests,
  without downloading 30 GB.
- A texture of a new zone is not cleared until its writer has been looked at: add its family to "textures" by hand. The test
  `test_writers_of_cleared_textures_read_no_new_picture` fails when a checked writer starts to open pictures.

## Sync (`shared/`)

- An ID holds the forest type, so a build that renames types loses them: between the zone draft v39 and the nightly of 2026-12-29 the trees away
  from the roads went from `far_narrow_a` to `far_tree_oak_forest_b` (about 31,000 in 49 tiles of ti_0_0). Everything else had the same ID in the
  built zone and in the streaming level, at the same place to the digit. An edit of a renamed tree becomes a conflict, not a wrong change.
- A street lamp is a forest row and, apart from it, a `SpotLight` 1.2 m in front and 8.4 m up. Moving only the post left the light in the air.
- The yaw of a tree that stands alone carries +1080 and gets or loses it with its neighbours: it must not count in the order of equal IDs.
- `s:` shapes are not all merged pieces: the speed camera box (`props/radars/radar_box`) is one model used five times in ti_0_0.
- Rows of `t_*.trees.json` cannot carry an ID (they are plain lists) and `objects.lua` gives every unknown field of an entry to the engine. So the
  first ID of a moved thing is in a file beside them (`z/<zone>/shared_edits.json`).
- 2.2 million forest items through numpy one by one: over 2 minutes; with plain `math` 21 s.
- **Seen only in BeamNG** (2026-12-30, beamng/verifica/sync_godot): the ground raised beside a wall came through half of the road behind it, and
  a house with a flat foot hung 3.3 m over a slope. `check` was right all the same: it compares the two maps, not how they look. Look at the
  picture of each edit in Godot too before sending; both faults were there. The panel now holds the brush off roads and tells of such houses.
- **The editor panel.** `override.cfg` does not switch on editor plugins: the panel's test runs in `godot/game_panel_test`, links to the game's
  folders with a `project.godot` of its own. A `.glb` read with `GLTFDocument` in the editor gives `ImporterMeshInstance3D` nodes, which are
  not drawn: they must become `MeshInstance3D`. A dock in the Inspector's slot is hidden behind its tabs: the panel has a column of its own.
- Edits are not written in GDScript: `Vector3` has 32 bits and the package does not know the asset, group and fields of a thing. The panel writes
  what moved, Python takes the rest from the map.
- `shared/assets/fetch.py --help` takes `--help` for a folder and starts to download into it.

## The game (godot/game/)

- **Headless Godot has no renderer and loses GPU-only data when it saves.** `ArrayMesh` and `ImageTexture` survive,
  `Texture2DArray` and `MultiMesh` come out empty without any error (terrain without texture, no trees). Save the images or
  the transforms in a resource of our own and make the GPU object when it is loaded (`terrain_layers.gd`, `instance_chunk.gd`).
- **`StandardMaterial3D` must not be loaded on threads while the game draws** (4.8-stable): setting one up holds a lock
  and waits for the main thread, which wants the same lock every frame. The load then hangs for ever, about one time in
  ten with slow frames and every time with fast ones (seen with gdb: a worker holds the mutex, the main thread waits
  for it). Our own shaders with `ShaderMaterial` do not take that lock: 51 jumps between Magliaso and Airolo in a row
  without a stop, 0 before. `tests/jump_test.tscn` repeats it.
- Do not wait for workers with `OS.delay_msec` in a loop either: they may need the main thread. Await `process_frame`.
- A test given with `--script` cannot use autoloads (`Identifier not found`): make it a scene and run the scene.
- One ray per wheel falls into the cracks between road and kerb meshes and then jumps the kerb in one step (28 kN on a
  wheel). Six rays along the wheel, with its round shape, fixed it.
- `HeightMapShape3D` in Jolt works at 257 x 257 with a uniform scale of 1.5.
- `WorldBoundaryShape3D` in Jolt is finite: a car driven for a minute falls off it.
- Two packages whose tiles overlap draw on top of each other: test zones need tiles of their own.
- **Road textures that flicker while driving** had two causes, both invisible in a still picture (the camera moved by
  2 mm a frame: 0.05 % of the pixels jump). (1) The see-through road wear (blotches, patches, seams, tracks) had one
  common `decal_order`, so the renderer sorted it by distance and the order changed while turning: 1.8 % of the pixels
  change, up to 85 of 255 levels; with an order of its own for each kind, 0.004 % (`tests/flicker.tscn -- --order`).
  (2) The coarse terrain far away came up through the road: at a vertex every 6 m (from 300 m) over 9.7 % of the road
  surface, every 12 m 26.7 %. The coarse levels are now lowered where they would cover the exact ground (`_drops` in
  `build_pack.gd`): 0.01 %. The first test, the camera moving 4 cm a frame, showed 27 % "flicker" that was only the
  texture passing by: move less than a pixel.
- **The far view's quadtree took 40-60 ms in the frame where the car enters another tile** (three kinds, 3,600 cells, in
  GDScript, on the cloud's CPU). A worker works it out from copies and the main thread only takes over the changes: the longest
  frame of `tests/far_test.tscn` went from 66 to 15 ms. While the worker thinks no far cell may be added or let go, or its
  plan speaks of cells that are gone.
- **Steps while loading a full zone** (`tests/far_test.tscn` flies over it and names the slowest pieces): a terrain tile with
  holes made of 131,000 collision triangles stopped the game for 0.14 s (now a height field with open vertices plus a few triangles,
  4 ms); a tile's verge grass is up to 2,000 nodes, 46 ms in one frame (now 24 nodes at a time within the budget; they
  also leave slowly).
- Jolt's height field cuts its squares from south-west to north-east (rows from the north), not the other way as a comment of
  ours said: the drawn ground and the one the wheels felt differed by up to 2.8 m on cliffs. `tests/holes_test.tscn` checks
  the height with rays.
- **Repeated things (trees, grass) in squares of one size** made 80,000 nodes and 16,400 draws for a full zone: 34 kinds of tree a
  tile, most with fewer than 4 in a square. The detail level is now chosen for each instance in the vertex shader (`InstanceChunk.lod`
  in the MultiMesh's custom data), so a square can be as big as its triangles allow: 7,900 draws at the same place.
- A full zone crashed the software renderer in the cloud ("mem is null" with 10 GB free): it maps every small buffer, and
  Linux allows 65,530 maps a process. `sysctl -w vm.max_map_count=1000000` in the container; a real graphics card has no such limit.
- The lakes ended at 6 tiles while the ground goes to 10: a dry brown bed. Water now has the ground's radius.
- **PhysicsServer3D called from a worker thread only queues the call**: the main thread does the work later, so building Jolt shapes
  in a worker (even through a space of our own) wins nothing. The shape is made when the body enters the scene, 10 to 27 ms
  for a full collision cell. Cells are now cut into bodies of at most 1,200 triangles and a tile's ground into 16
  height fields, added one at a time within the frame's budget.
- Letting go of a dictionary with 3,000 dictionaries takes 6 ms: hand it to the next worker task.
- Measured flying from the Malcantone into Lugano at 180 m a second (cloud, 4 cores): 187 frames of 1,172 took over 6 ms before
  these changes, 27 of 873 after.
- A new `class_name` is unknown to `godot res://scene` until `godot --headless --import` has run once ("Could not resolve
  external class member").
- **`load()` of a shader does not make it on the GPU side; its first user does, and holds the shader's lock while it waits for
  the main thread.** With a loading screen (two quick frames before the zones are read) the first user was a worker: 2 starts
  of 9 stopped for ever at "progress 0", main thread waiting for a lock (gdb). `world.gd` now calls `get_rid()` on every
  shader first: 24 starts of 24 went through. The cause was read from the stacks without symbols, the fix from the count.
- `get_viewport().disable_3d` must be put back as it was, not to `false`: the jump test turns the 3D off itself and became
  ten times slower.
- `timeout -s KILL xvfb-run godot` leaves the Godot process alive: the next runs share the CPU with it and all look slow.
  Put the timeout on `godot` itself.
- Output of `print` stays in a buffer when a run is killed: use `printerr` in a test that may hang.

## Cars and sound (godot/game/car, godot/game/audio)

- **A class that a `--script` test uses must not name an autoload, not even through another class**: `Car` read a constant of
  `NearSolids`, which uses `WorldOrigin`, and flat_test printed compile errors. The collision layers are in `car.gd` for that.
- `_set` is a virtual method of every Object: a helper with that name does not compile ("signature doesn't match the parent").
- A test scene whose script fails to parse never quits: always run Godot under `timeout`.
- The help with the counter-steering measured the slide at the centre of mass, which in a tight clean bend moves sideways too: the
  wheels turned by themselves. Measured at the rear axle it is zero in a clean bend.
- The clutch bit at 1,300 rpm with the gas down, where a turbo gives nothing: 0-100 in 6.2 s with 300 hp. It now holds
  more revs the more gas there is (5.0 s).
- Contact impulses: a wall touches the box in several points and each has a part of the blow; add them up.
- **Sounds: what michi thought** (30.12.2026). Our own synthesis (`make_sounds.py`, first version): "tutti robotici". Engine loops out of
  recordings, glued from pieces of 0.1 s: "ancora troppo elettronico". The program firing-order: liked, so the engines are that simulation,
  live, in `godot/engine_sim`; everything else is cut out of recordings. Measures of levels and spectra had called all of them fine.
- Why the glued loops sounded electronic: each turn of a real engine is 0.7 to 0.9 like the one before (correlation), in the loops only
  0.5 to 0.7. Long untouched stretches of the recording that follow the revs reach the real value; written, then not needed.
- Many videos have music under them: an rpm tracker then "finds" an engine that stands still on the notes of a scale.
- AudioStreamGenerator: headless Godot (Dummy driver) mixes 4096 frames at once, so a buffer of 0.06 s is empty for part of each turn and
  the recorded test crackles. Look at `get_skips()`. With a sound card 50 ms ahead should do; not yet heard on the PC.
- Since the shaders are compiled before the map loads, menu_test and around_test never go on with `--headless`: run them with
  `xvfb-run` (30.12.2026).
- Drifting (30.12.2026): turning the aids off is not enough for who drives with keys. The test's clumsy player (keys all or
  nothing, 0.2 s late) spun the Sportiva at once. What holds the slide in the drift mode: the front wheels follow the way
  the rear axle goes (0.8 of the angle: with 0.95 the slide ends by itself) and answer how fast the angle grows.
- The automatic gearbox ruined every drift: it shifted down during the handbrake and up on the spinning wheels. In the
  drift mode it goes by the car's speed, keeps the gear while the car slides and does not go below second.
- Clutch pedal on a key: let go at a fixed pace it stalled the Rally 4x4 even with gas (four wheels with full grip). With some
  gas the clutch now waits for the revs. The idle control of the automatic (0.9 Nm per rpm) never lets an engine stall:
  with a pedal it has 50 Nm at most.
- Letting firing-order's engine stop (`hold(0, 0, true)`) makes a blow of up to 0.98 in its last turns: it is faded out.
- `car.speed` is of the last physics step: after setting `linear_velocity` in a test, wait two steps before reading it.
- Damage (30.12.2026): the body bends in the shader and not in the mesh, so a blow costs 0.5 ms and 0.1 ms a frame while the
  cage swings (measured in the cloud), with any model. `BaseMaterial3D.get_shader_rid` is not open to scripts, so a standard
  material cannot be extended: `CarCage.bend` copies its values to our own shader. A value it does not copy is lost.
- An `ImageTexture3D` that was never made is 1 wide, not 0: the test for 0 never made ours, and the car looked crumpled.
- Particles that are not born yet have the scale 0; with `BILLBOARD_PARTICLES` they are drawn at full size, black, unless the
  material has `billboard_keep_scale`.
- The contact impulses of one wall add up to more than the car's change of speed: damage goes by the change of speed.
- **The first hard blow held the picture** (57 ms on the main PC, 31.12.2026; 3.6 s in the cloud with empty shader caches, the second
  blow nothing). Splinters, steam and the cracked windscreen were materials made at that moment. Making them earlier was not
  enough, and drawing them in `ShaderWarmup` changed nothing: its small picture has other effects on, and the card's program
  depends on those and on what the mesh stores for each point. Now `CarDamage.draw_ahead` draws them, tiny, in the first
  20 pictures of the real scene, the cracks on the windscreen's own mesh: 0.18 s against 0.17 s for the later blows.
- The Sportiva with 1000 hp (31.12.2026): the engine alone was easy to drive with the aids on, but its strong clutch stalled it at
  once with a pedal, and holding the pedal back only made it swing between stalling and wheelspin. While a car pulls away with
  gas the clutch now takes only what the engine gives at useful revs (`CarEngine.slipping`), measured by the car's speed: the
  wheels' speed is wrong as soon as they spin. It helped the other two cars as well.
- firing-order has a level control like a recorder's: do not make its volume follow the revs a second time.
- Wikimedia Commons answers 429 after a few quick downloads: `fetch.py` waits 25 s between files and respects Retry-After.
- Every loop file has 0.1 s of its end before its start, and Godot loops from there (`loop_offset`), away from the unsettled first
  block of the codec.
- All sounds are loaded when the game starts, because a `load()` during the map's threaded loading can wait for ever.
- Headless Godot mixes audio: `AudioEffectRecord` on the Master bus gives a WAV to measure (tests/sound_test.gd). Levels
  and spectra were checked that way; only a person can say whether it sounds good.
- With a real-time clock the audio of a `--fixed-fps` run is wrong: run sound tests without it.
- drive_test's driver follows the asphalt blindly: after any change of the car it may hit a wall that it missed before (Magliaso,
  29 s). It now prints what it hits; look there before blaming the physics.

### The off-road buggy (2.1.2027)

- `carlib.to_object(at=...)` subtracts `at` from the points: parts drawn in their own axes (the links) must go in with `at` zero and get their
  place afterwards. The dampers first hung in the air beside the car.
- A cross tube of the frame came through the bonnet as two dark wedges that looked like wrong normals: look for what lies under a surface first.
- Letters of the left side are not a mirror image; turned round on a sheet that is not flat, they must be laid on it anew, or half of them sink into it.
- `Garage` names the whole game and so needs the autoloads: a `--script` test loads `garage/<id>.gd` itself. `tests/car_look.gd` was a `--script` too and
  drew every car without wheels since the body has a mirror; it is a scene now.
- Long soft springs: the wheel rests 18 cm above its lowest point and 26 cm under its highest. With 0.86 of the grip and the centre of mass at 0.70 m the
  car slides before it tips over (half the track over the height: 1.3 g, the tyres give 0.94 g).
- The spare wheel's holder had three arms; inside the round rim that read as a real maker's badge. Now five. Look at round parts from afar for such likenesses.
- After a jump its springs went 20 cm past their end. What helped: the rubber stop begins earlier on a long travel, more damping on the way in, and a limit
  of the wheel's load that grows with the car's mass. A higher and shorter box that collides made it worse: the box had caught part of the blow.
- `use_car` from one car to another sends no `ready_to_drive`: a test that waits for it must `jump_to` first, or it waits for ever.
- `Tyre.loose` counts on ground whose curve needs much slip (third number of `GROUND` over 1.4), so a new loose ground needs no other list.

## Sky, light and water (godot/game/world/daylight.gd, graphics.gd, night_lights.gd, shaders/sky, water)

- A sky shader that uses `TIME` or `POSITION`, or a sky material whose parameter changes, makes the engine draw the
  sky's reflections again every frame. What moves all the time (the clouds) goes through a global uniform instead; the
  material changes only when the hour does.
- A function that leaves a cloud march early must scale colour and cover by the same factor: with only one of the two there
  is a bright band where the clouds end, just above the horizon.
- `VERTEX` in `fragment()` is in view space: `normalize(VERTEX).y` is the height on the screen, not in the world. Used as the
  slope of the view it drew a white line across the middle of the picture on every lake.
- In the depth texture 0 is the sky: unprojecting it divides by zero.
- Godot 4.8 has no ready ray traced effect. `RenderingDevice` has the pieces (`blas_create`, `tlas_create`, ray queries), marked
  experimental. The cloud's software Vulkan (lavapipe, Mesa 25.2) supports ray queries, so such shaders can be tried there.
- Ray queries from a compute shader (`world/ray_tracing.gd`), what cost time:
  - `RDAccelerationStructureInstance.hit_sbt_range` must be -1, or the engine refuses the build ("invalid hit shader binding table range").
  - `RenderSceneDataRD.get_cam_projection()` is already the corrected one: y down, depth 0 to 1 and reversed. A pixel is
    `inverse * vec4(uv * 2 - 1, depth, 1)`. With the usual corrections made once more every ray started at the camera, and the
    pictures still looked almost right. A mirror ball (`ball=` in `tests/look.tscn`) and the occlusion alone (`debug=rt`) showed it.
  - `RenderingServer.environment_bake_panorama` has north at the left edge, then west. Read it back only some frames after the sky has
    changed: before that it is black or old. Its content is the engine's own mirrored sky, so light of the hit / light of the sky exchanges
    one for the other and leaves the material's Fresnel to the engine.
  - The engine's picture of the reflections (`needs_separate_specular`) can be changed at POST_SKY, with and without MSAA; at POST_OPAQUE only
    without. A clear coat is not in it.
  - The engine's SSAO picture cannot be replaced: the engine draws it after PRE_OPAQUE. Ours goes to the shaders as a global texture (`rt_ao`).
  - Giving a `Texture2DRD` another texture inside a render callback breaks the materials of that frame ("Uniforms supplied for set"): make a
    new `Texture2DRD` and keep the old one for some frames.
  - On `WorldOrigin.shifted` the camera has not moved yet: choosing what is near in that moment leaves out everything. Choose in the next
    `_process`. `shift=x,y` in `tests/look.tscn` takes the first picture after a shift: it is the same as before it.
  - Time limit a frame: one limit over the walk through the tiles and the copying of meshes left nothing for the copying on a slow CPU, and
    the nearest house could come last. Now the walk runs every 0.35 s, the copying every frame, nearest first.
- Forks of Godot with NVIDIA's path tracer (NVIDIA-RTX/godot, bailaiOWO/rtx-godot, Phreakyx/godot), read on 2026-12-30, not tried: full
  path tracing on Vulkan, noisy without DLSS (NVIDIA cards only), whose files have NVIDIA's own licence (name and logo shown, notice before a
  sale). Custom shaders had open faults (issues 1 to 12 in pcanilho/godot, NVIDIA-RTX/godot issue 19).
- `await RenderingServer.frame_post_draw` never returns with `--headless`: the shader warm-up made every test without a display wait for ever.
- **The start hung about one time in three on four cores** once there were more and larger shaders: all worker threads
  waited inside the map's loading. The likely reason: Godot compiles shaders on those same workers, and none was left. `world/shader_warmup.gd`
  now draws one quad with every shader before the first loading thread starts: 10 starts of 10. A new shader goes into its list.
- With the loading screen `disable_3d` is false again after `ready_to_drive`; a test that goes on loading must set it once more, or
  the cloud draws two seconds a frame and seems to hang.
- `tests/look.tscn` takes many pictures (hour, quality, place) in one start; `tests/sky_look.tscn` only the sky, in 15 s.

### Loading looked hung after the graphics merge (it was the software renderer)
- Symptom in the cloud: a jump took 58 s and "running 24" stood still for seconds. Cause: `Sky.PROCESS_MODE_REALTIME` with
  volumetric clouds is drawn also with `disable_3d`, and lavapipe needs seconds for each frame; finished jobs wait for a frame.
- The tests (`look`, `shots`, `jump_test`) load with `BG_COLOR` as background and switch the sky on only for the picture:
  Lugano (880 pieces) is then complete after 31 s. This says nothing about the game on a real card.

## The video at the start (ui/intro.gd)

- A Control inside a `CanvasGroup` (needed to fade several layers as one picture) gets no size from its anchors: it stayed
  0 x 0 and the video played without being seen, with every check of the test green. The size is set by hand, and the test
  now compares it with the window.
- Without the group the fade lets the picture under the video (the still sign) shine through.
- `RenderingServer.frame_post_draw` never comes in `--headless`: `ShaderWarmup` waited for it and every headless test of
  the whole game stopped before the map. It returns at once there now.
- Under the video the map loads in steps of 3 ms a frame (`world.gentle`): longest frame 91 ms without a graphics card, and
  Airolo (one tile) was loaded before the 5 s were over.

## The look of menu and loading screen (ui/ui_theme.gd, ui/map_sheet.gd)

- michi, 1.1.2027: the dark blue screens looked like generic AI design. Now: a printed Swiss map sheet, with the yellow plates of the hiking
  signs for what is chosen. Blue and orange are for the logo only. No rounded boxes, no glass, no gradients.
- The loading map needs no data of its own: `terrain/*.res` (heights, layers) goes to the card as two small pictures and a shader draws
  height lines, shade, woods and lakes; roads come from `traffic/ticino.net`. 80 tiles are read by a worker, 0.3 to 0.9 s in the cloud.
- Lakes are "below the lake's level", so the level must depend on the place: the Magadino plain lies lower than Lake Lugano.
- `TrafficNet.flags` tells a motorway (FAST), the speed limit does not: pass roads have 80 too.
- The edge of the known ground looked like a cliff with height lines: the shader leaves out a pixel that has no ground near it.
- The menu with the whole world is slow on the software renderer (over 5 minutes since volumetric fog): `menu_look` shows all pages in 5 s.
- `garage_test` headless in the cloud: "from foot into the jet" and "out of the jet" fail also on 8546ca38, not because of the menu.
- `intro_test` waits for a drawn picture and never ends with `--headless`.

## The car page of the menu (ui/cars_page.gd)

- The preview is the car in the scene, not a SubViewport: no second copy of the body to keep equal, and the light is the
  real one. The camera is shifted with `h_offset` and `v_offset`; `ChaseCamera.follow` must put both back to 0.
- `albedo_color` is sRGB, so the car paints look dark as flat swatches: the swatches are lightened to match the car in the sun.
- A test must not take or change the car the player chose: `Game` reads and saves it only when it is the current scene.
- `/root/Driving` (gearbox, assists) belongs to the physics part; without it the menu has no such page, and
  `cars_test` puts a stand-in there.

### Trying the exported game in the cloud as a player gets it
- `godot --main-pack TicinoDrive.exe --script <absolute path>.gd -- --packages=<folder with the packs>` runs the Windows export on Linux:
  it shows what the export left out. The engine library is only for Windows there, so "bin/engine_sim is not there" is right.
- The loading screen switches 3D on again when it goes: set `disable_3d` after `ready_to_drive`, or the rest loads at the software
  renderer's speed (377 of 880 pieces in 177 s against all in 33 s).
- The start video (1920x1080, 60 fps, 6.4 s) plays in time in Godot 4.8 even without a graphics card, with its sound at the
  level of the file (checked with `--write-movie`), and its last picture lies on the sign of the loading screen to the pixel.
  It is in git (15 MB): change it rarely, every version stays in the history.

### Far view: ground drawn twice after a crossing with four zones
- `far_test` failed about one time in three from Bedano 6 km south (8 tiles twice). When an old coarse cell goes, `_settle` shows the
  tiles that waited behind it, but the level 2 cell at the same place was not cut again (`_cut`). A test that depends on the order in
  which files arrive must run several times: 6 of 6 passed after the fix.
- "1 tile without houses" was the test's mistake: a lone hut that the coarser levels leave out is drawn only with the real tile.

### `far_test` that seemed not to load: most likely the slow disk (30.12.2026)
- Right after merging the graphics settings and big exports, two headless starts had nothing after 55 s. My debug prints looked like a
  lock, but they were 0.1 s apart and showed only the first 2 seconds: give such prints a time, not a frame count.
- A start reads 1.1 GB. With the packs out of the disk cache the first seconds look the same (24 running, 13 reading, nothing there)
  and it goes on. 24 starts four at a time on four cores, and about 30 others, all loaded. No lock was ever caught, so the slow
  disk is the likely cause, not a proven one.
- The game now writes a warning to its log (user://logs) when nothing came for 15 s, with the files it waits for
  (`_tell_stuck` in world.gd). In the cloud: if `rchar` in /proc/<pid>/io grows it is the disk; if not, take the stacks with gdb.

### Breaking things at run time (31.12.2026)
- `ArrayMesh.surface_get_arrays()` and `MultiMesh.set_instance_transform()` fetch the buffer back from the graphics card: 28 ms on an
  RTX 4070, and it does not show headless. So `mesh_file.gd` reads the triangles from the packed `.res` on a worker, and a changed
  MultiMesh is built anew from the chunk's own list.
- The physics stops the car in the step in which it touches a wall. A wall that is to break must be gone one step earlier.
- Collision made of loose triangles has no thickness: rays along the car's way miss a wall that runs the same way. Those are caught
  by `Car.struck`, with `give_back(1)` first.
- Never read a file in the frame of the blow: with a busy hard disk one read took 4.6 s. A wall whose mesh is not there yet holds.
- What a handler writes into `car.hit` after the car's step is wiped before the sounds read it: `Destruction` runs before the car.
- `ConcavePolygonShape3D` bodies are cut with one prism, only the picture gets the ragged border: 3 ms instead of 7 to 12.
### All 87 zones (31.12.2026)
- `tests/zone_test.tscn` opened every zone of the draft release at up to four places: ground under each, no tile without it. The disk of
  the cloud does not hold 43 GB: batches of three zones, downloaded and deleted.
- What no zone alone shows: the 87 manifests are 110 MB of JSON, 3 s and 950 MB at each start. The game keeps only what it needs in
  `user://zones.cache`, by name, length and date of each pack. Parsing on all threads did not make it faster.

## Asphalt that flickers only with all the zones (31.12.2026)
- michi saw the asphalt flicker with 87 zones after the two earlier causes were fixed (order of the wear layers, coarse
  ground through the asphalt). Hours went into measuring it here with four zones: reflections, bounced light, occlusion,
  shadows, anti-aliasing, wear layers. None was it, because it does not happen with four zones.
- Cause, found by the trees thread in the game's log on the PC: "Too many instances using shader instance variables".
  Every far cell has shader numbers of its own (`covered`: the tiles it must not draw). Godot's default has room for
  4,096 instances; the cells beyond draw all their coarse ground, also through the road.
- Fix: `rendering/limits/global_shader_variables/buffer_size=524288` in project.godot (16 places an instance, so 32,768).
  `tests/instance_limit_test.tscn` puts up 6,000 cells: 1,904 without numbers before, none after. It needs a real
  renderer: the headless one has no limit and never says anything.
- Lesson: when a fault shows only on the PC, read the log of that run first, and test with everything installed.
- Measuring flicker as "pixels that jump and come back while the view moves" counts asphalt grain and passing edges:
  it said 18.8 % where nothing was wrong. From 18 m above, with 2 mm steps, the grain is gone (0.01 to 0.05 %).
- A part of a broken mesh without triangles left has a negative box: `AABB.intersects` then writes an error a frame.

## Packs on a hard disk
- One start in Lugano opens pack files 24,302 times at 21,523 places. On a hard disk that is minutes of seeking, so
  `world/read_ahead.gd` reads the near packs in one go, with low priority, while there is RAM. It waits until the first
  thing is loaded: before that it does not know where the car is and read the wrong zone.

## Tests that fail for reasons of their own (31.12.2026)
- `destruction_test` said "nothing to hit: house" after the new trees were merged. It waited 200 frames for the meshes near the car;
  without a display those are over in a moment while 947 files still wait. It now waits by the clock (about 11 s here).
- `race_test` needs an empty `--times` folder: with the times of an earlier run it says "FAIL the time is kept".
- A big oak stops a car at 70 km/h, as it should: that case is tested with `--holds=1`. Rails near Mezzovico, not Magliaso.

## Traffic (31.12.2026)
- Traffic lights (1.1.2027): the packs hold none, the game draws them from `ticino.net` (`poles`: mast with an arm and one or two heads,
  pole at the roadside, small head between the carriageways). `traffic_net.py --osm osm_ticino.json.gz` makes them by the rule of the
  pipeline, so a mended rule is in the game before the zones are built again.
- A light belongs to the end of a link. With a node of its own only beyond 22 m from a junction, cars stopped up to 14 m past the white
  line; from 7 m on it is under 3 m for nine of ten. Behind it lies a short link without a light: there only who has got the way counts as
  coming while the light is red (`_coming`), or the side street waits for cars that stand at red.
- A car kept the way it had got on green while the queue beyond held it up, and drove off on red: it gives the way back.
- Lamps at 5 times white turn white at night: 1.3 when the street lamps are on.
- `--packages` is a folder. A list of files is no error: the game waits for ever with 0 tiles (9 minutes lost).
- Pictures with a camera of their own: hide CarShade too, it is not a child of the car.
- A thin dark sheet with soft edges hung over the junction in the pictures of Cappella Agnuzzo, by day and night: it was the test, not the map. DrawAhead holds
  small things before the camera for the first 20 drawn pictures and `--eye` saved after 4 (found by the game thread). `--eye` now waits 30 before the first picture;
  the same place is clean, also with the camera turned by 12 degrees. Something in the middle of the picture that no mesh explains: turn the camera first.
- Data: the level's own `ai/roads.json` is enough. `gatedRoad` must be ignored (the zones gate everything near their borders, so Ponte
  Tresa was cut out). Lanes round traffic islands are 2.7 m wide: a minimum of 3 m cut Magliaso from Agno.
- The first file was 37.5 MB; whole centimetres, bytes, fewer points and no tiny dead ends made it 10.4 MB.
- Cars must know their way several junctions ahead: a way chosen only at the junction let them run into each other on chains of tiny
  links. The choice is a hash of car and link, so it is the same whenever it is asked.
- Gridlock at the Caslano roundabout: splitter islands had been taken for roundabouts (now: one-way loops by shape), and a full ring never
  empties: a car enters only below 62 % and only with room behind the exit. Side roads need somebody who lets them in.
- A thing the player hits must be a body of the physics one or two ticks before the contact: a kinematic body has no mass to give way,
  the car stops as at a wall. `TrafficSim.touch` looks two ticks ahead.
- The thread and the main thread take turns, no locks: the main thread writes into the simulation only between two steps. What is on the
  screen is one step (0.1 s) old, and the bodies use the same old places.
- Models: the first skin was wound the wrong way, and the picture showed the inside of the far side. Look at a picture before
  anything else is built on a model.
- `_drive` went through a lane's list while cars that change lane left it: "Out of bounds get index", and the rest of the step was
  lost. It showed only in `jump_test`, because the output of the other runs had been cut to their last lines. Always look for SCRIPT ERROR.
- The clock check of `race_test --race=103` ("the clock and the steps agree") fails by 3 to 5 s also without the traffic (game branch at
  91d6fa44, measured on the cloud): not from here, not looked into.
- `--fixed-fps` in a test runs faster than the clock, so `stats.late` counts steps there that are in time in the game.
- Pictures with the map take 1 to 4 minutes with the software renderer: nothing else beside it, `RenderingServer.render_loop_enabled = false`
  until the picture. Two at the same time passed the time limit and gave nothing.
- Cars drove into each other at junctions (124 pairs in 150 s at Lugano). Causes: two ways that leave the same lane do not count as a
  conflict, so nobody looked at the tail of a car that turned off; a short lane between two junctions let a car stop inside the one behind
  it; ways of neighbouring junctions that cross are not in the file at all. `TrafficSim._guard` now looks at the real places of the next
  1.4 s within 700 m of the player. Who has waited 5 to 10 s goes on, or two cars wait for each other for ever.
  Left: 0 to 46 pairs in 500 s at the greatest amount, most in Lugano. `traffic_sim_test.gd` counts them and says why.
- "Normal" and "rush hour" looked alike in the afternoon, for both were near the limit of cars. The limit, share and queues are now set for each amount
  (`LIMITS` .. `DENSE` in `traffic_sim.gd`): 85 against 448 cars at Magliaso at 16:30.
- `tests/traffic_test.gd --hit=1` picks a car that stands, in dense traffic each time another scene: one failed check of the soft hit
  in five runs is the scene (a third car pushed), not the code. Run it again with another `--seconds`.
- Cars that pull out to pass the player's standing car were held by `_guard`, which saw that car in their way: it leaves out what they pass.
  On the busiest roads few get a gap to pass, before as now.
- `--script` tests compile without autoloads, and a class that names one fails even through another class.
- The shader read the packed lamps and plate with `int(x + 0.5)`: above 8.4 million a float has no halves, it rounds to the next number, and every
  braking car with an Italian plate would have blinked. Whole numbers in a float are exact up to 16.7 million: `int(x)`. Seen in the night pictures.
- `traffic_test` said "0 cars" on the PC: it had been started without `--traffic=1`, and a game inside a test has no traffic unless asked
  (`Game._ready`). The same happens in the cloud. The test now switches the traffic on itself, and stands at the customs when no place is given. A
  test must not need an option to test its own subject. `start_test` now starts the game as a player does and counts the cars.
- A picture of the owner's seemed to show a car on the wrong side (Lugano, tile 25_16, 31.12.2026, build eleven). Looking backwards, the
  player stood in the mouth of a side road. Measured in the picture (the known width of the player's car gives metres at each height below
  the horizon), the white car was 5.9 m from the player's axis, the lane northwards is 5.3 m from it by the data, the centre line 7 m: it was
  in its lane. Check with the lanes of `ticino.net` before changing the rules.
- Passing a standing car always went 2.7 m to the left, over the middle, even when that car stood half beside the road. Now only as far as it takes, not at all when
  it stands left of the lane's middle, not back in while still beside it, and back behind it when it drives off. `traffic_sim_test.gd --face=1`.
- Before writing a remedy for something the game thread was told of, fetch its branch: the preparing of the first vehicle was written
  twice the same night (`DrawAhead` stayed).
- Vehicles from Blender: triangles in a .glb run the other way round than in Godot's arrays (`make_traffic.py` turns them). The number of the plate goes
  in the same number as the lamps (times 8), a float holds 24 bits. The glass is a second surface with its own shader, both with
  `traffic_move.gdshaderinc`, or the glass stays behind when the car moves.
- Masts of traffic lights hung in the air or stood on the lane (build 31, Cappella Agnuzzo: up to 0.46 m). The height was that of the AI lane's middle, the
  side its half width plus 0.9 m, and the real asphalt is wider. Of 503 poles 354 were more than 5 cm off and 220 on a lane. Anything that stands beside a road
  takes height and place from the finished surfaces (`light_feet.py`: lanes, pavements, islands, terrain), never from the AI roads. Where no place is near
  enough for a longer arm (5 m at most), the mast becomes a pole at the roadside; the small head of the middle is left out without an island.
- The first count of those feet said 1 of 412 approaches wrong; the PC found another, and measured again build 33 had 17. Two causes: only `roads/` was read, while
  places made by hand (`props/rampe_lugano`) bring their own pavement and walls and tunnels stand elsewhere, and four zones were measured from an older draft than
  the packs are made from (ti_1_0: ticino-zones-v41; ti_0_0, ti_0_m1, ti_m1_0: v40). Now all surfaces are read, 0 of 412. Measure on the draft the packs come from.
- A zone unpacked with only its `.dae` has no shapes at all (they are `.cdae`), and every foot then looked wrong or right against the bare terrain. `light_feet.py`
  stops when a zone has no lane near its lights.
- What hangs on a longer arm is marked in the mesh with UV2.x = -9. Below 0 is not enough: the number plates use -2 to -1.
- After a merge that brings a new `class_name` the game must be imported once (`godot --headless --path game --import`): without it `FarLights` was unknown, the
  picture run printed script errors for ten minutes and 15 MB. `traffic_test.tscn --hit=1` needs `--fixed-fps 60`: without it the soft hit failed once.

- Liveries (2.1.2027): a picture chosen in the shader by the direction of a face gave a dotted line along every corner: the four pixels of a group asked for
  different views. Read all views first, choose afterwards. `make_liveries.py` holds VIEWS and SIZES, `traffic.gdshader` the same numbers: change both.
- `ticino.net` counts from the corner of tile 0_0, which is BeamNG's (-7230, -4731), not its origin: the first outline of the Blenio valley lay 8 km off and
  the coach never came. `traffic_sim_test.gd` now prints which kinds drove (`kinds:`).
- Open: lanes of `ticino.net` run over the traffic islands. In ti_1_0 (package of phase 1) 479 m on 150 links have their middle less than 0.8 m from an island
  (146 m right on one), 820 m less than the half width of a bus; e.g. links 11000 and 52245, the exit of the roundabout at BeamNG's 5009, 2481. It is so for all cars,
  buses only show it. Remedy: `traffic_net.py` moves the lanes to the right of the islands (meshes `roads.islands_*` of the zones), kerb to kerb, and is run again.
- White paint and orange as bright as in the photos burn out in the sun of the game: the liveries are drawn darker than they look.
- `cars/traffic/bus.py` and `build.py` have CRLF line ends: Python's `open().write()` without `newline=""` turns the whole file into a change.

## The game stops for ever while loading (31.12.2026)
- `jump_test` froze in 5 of 5 runs after the new trees, and on the PC 6 of 9 starts did, with three copies at once. The tests of the
  merge had passed: jump_test had run just before it, not after. Run it after every merge that touches loading.
- `Shader.get_shader_uniform_list()` on a worker is answered by the rendering server on the main thread. In `jump_to` the main
  thread waits for a pool task (`_update_tiles`), and Godot gives low-priority tasks 30 % of the pool: one thread of four. So that
  thread waits for the main one, and the task the main one waits for never gets a thread. Lines printed before and after both
  calls showed it at once; gdb without symbols only showed who sleeps.
- Never ask the rendering server for an answer on a worker, least of all under a lock: shader uniform lists,
  `surface_get_arrays()`, `MultiMesh.get_instance_transform()`, `duplicate()` of a ShaderMaterial (it lists its properties).
- `world/pool.gd`: `Pool.wait(task)` instead of `WorkerThreadPool.wait_for_task_completion` on the main thread. It answers the
  rendering server while it waits. With it alone, and the faulty call still there, 3 of 3 runs with 20 jumps finished.
- The car floated on a sloped start place in the menu: it is held there, so its springs do not lay it down. `Game._ground_up`.

### Trees and soft changes (31.12.2026)
- **Instance uniforms have a hidden limit**: 4,096 nodes at the default `rendering/limits/global_shader_variables/buffer_size`. Beyond it
  Godot prints "Too many instances using shader instance variables" and the node keeps the default value. With all the zones the far
  view has more cells, and those over the limit drew the coarse ground through the asphalt. Five test zones do not show it.
  Every node whose shader has instance uniforms takes 16 places, a MultiMesh too. Counted at the highest settings after a long jump:
  34,267 drawn nodes, so the size is now 1048576 (65,536 nodes, 16 MB). `bench.tscn` prints the count.
- **A change over between two versions of a thing needs no timer**: on the last ring of tiles both the real tile and the far cell
  are in the scene, and both shaders take the same pattern of pixels (`shaders/fade.gdshaderinc`), one its complement. The distance is
  the greater one of east and north, because tiles are loaded in a square. The far cell may leave out pixels only while the real tile
  is there (`both`), or a late tile would be a hole.
- **Never copy materials on the loading threads.** Copies made there with `get_shader_uniform_list()` stopped the loading for ever
  in 8 of 8 runs of `jump_test` with 20 jumps, and never without them (4 of 4). An `instance uniform` does the same job and needs
  no copy. Run `jump_test` several times at once after any change to what the workers do; one good run proves nothing.
- The engine's `VISIBILITY_RANGE_FADE_SELF` draws solid things among the see-through ones: two levels of a vineyard then changed their
  order from frame to frame. The change over is in `world.gdshaderinc`.
- To find what jumps: `bench.tscn --still` keeps the camera and moves the world's focus along the road; any change is a jump.
- The trees are lists refilled on a worker every 7 m, one per model, level and quarter round the camera. Lists for each tile gave
  far more draws and could not be culled well.
- `timeout` on Godot's console exe under Git Bash does end the game too, but a second Godot of somebody else on the same graphics card
  spoils a measurement: look at `tasklist` before believing a slow stretch.
- A card that shows a flat picture must stand behind the tree in the sun's shadow map: at the same place its own shadow cuts it in two.
- Two of about 40 headless test runs in the cloud ended with signal 11 some 7 s after the start, at one address. The disassembly says:
  Godot's audio thread copies the bus list of a playing sound (six names) without a lock, while the main thread replaces it at each
  change of volume and frees it two frames later. Headless frames last under 1 ms, so an audio thread that is paused there loses. Not
  reproduced on purpose (20 runs of a stress script, with and without stops), and not seen in 24 exported starts at 60 fps. "The caller
  thread can't call propagate_notification" just before it comes from Godot's own crash handler and is not the cause.
- For a crash without symbols: subtract the load address, `objdump -d` round it, and compare with the stacks of a healthy run in gdb.

## Hitches of 0.1 s in Magliaso (31.12.2026)
- On the PC: 5 frames of 44 to 130 ms, 152 to 219 m into race 001, always there. Shaders and uploads were suspected. The same frames
  were long in the cloud with `--headless --max-fps 200` and no graphics card, so it was the main thread's own work.
- `Mesh.create_convex_shape()` for the collision of stones: up to 170 ms for one mesh, at the moment the car came near. Now a worker
  takes the outermost points in 48 directions out of the mesh's file as soon as the tile is there (`NearSolids._outermost`).
- How to find such a thing in ten minutes: a copy of the game in which a script renames every `_process` and `_physics_process` and
  wraps it with a clock, then the same for the functions of the one that is slow. Drive in real time, not with `--fixed-fps`.

## Frames that are too short (31.12.2026)
- One crash on the PC between two places, without a frame limit. While loading, a frame lasts a fraction of a millisecond, and Godot
  frees what its audio thread may still read two frames later (see above). Menu and loading now run at 120 fps at most
  (`Settings.calm`), and volumes are set only when they change audibly (`Sound.loud`). A likely cause, not a proven one.
- A car placed 5 cm above the ground hangs there as long as the menu holds it. At 0 cm it stands as it does after settling.
- **One run of the bench proves nothing about the worst 1 %** (2026-12-31, lakeside of Lugano, `tests/bench.gd --slow`). The same build
  gave 64 and 72 fps in two runs four minutes apart, and older ones 53 to 70. Two changes looked like a gain in single runs (at most
  120 new nodes a frame; not sending unchanged instance shader numbers of the far view) and gave nothing when measured in turn with
  and without them: 66.9 and 66.5 with, 64.3 and 72.1 without. Both were taken out. Measure A, B, A, B on a free PC.
- **A node whose shader has `instance uniform`s costs the engine 0.04 ms when it gets its mesh, not when it enters the scene**
  (2026-12-31, solved). For the numbers of the node the engine looks for a free place from the first place on
  (`MaterialStorage::_global_shader_uniform_allocate`), past the 25,000 nodes of Lugano. 100 new nodes in the drawing's setup:
  no mesh 0.03 ms, a plain material 0.7 ms, a world shader 4.4 ms, though none of them was in a scene.
  - So `PackedScene.instantiate()` on a loading thread makes the main thread's next frame long, whatever the limit for `add_child`:
    that is why frames with 120 new nodes were as slow as frames with 570 and the node limit gained nothing.
  - Now `TicinoWorld._work` takes the meshes off again and `_grow` gives them back, 30 a frame (`MESHES_A_FRAME`); `InstanceChunk`
    keeps its MultiMesh in `made` until it enters the scene. Lugano, in turn: worst 1 % 87.7 and 89.4 fps with (longest 14.5 and
    14.2 ms), 70.1 and 69.3 without (41.5 and 40.9 ms). Magliaso, once each: 98.3 and 90.6 fps.
  - My first version changed `build()` for everybody: `NearSolids._redraw` got a chunk without instances and the bins, benches and
    planters near the car were gone. All tests passed; only pictures of the same drive with and without the change, laid over each
    other, showed it. Now only the loading asks for it (`build(true)`), and `tests/loose_shown_test.tscn` guards it.
  - Still there: the engine can draw between `instantiate()` and the taking off (one frame of 3.7 ms setup seen), and the start of
    a map pays the search for every node. Fewer nodes a tile (packages) would help both.
  - How it was found: `--remote-debug` with `EngineDebugger.profiler_enable("visual", true)` sends the engine's own times of every
    part of the drawing ("Prepare Render Frame" was 13 of 22 ms); then small batches made on a worker thread, one property at a time.

## The first of a thing holds the picture (31.12.2026)
- With traffic one picture of 0.3 to 0.4 s came at a hit on the PC. The hit itself costs under 1 ms; letting a vehicle go and denting it
  need no new program of the card. What does: the first vehicle, the first dust and pieces of a house, the car's first splinters.
- `DrawAhead` draws them tiny in the first pictures of the world. `tests/draw_ahead_test.tscn` with empty caches, software renderer:
  first vehicle 4,825 to 20 ms, first pieces and dust 4,689 to 42 ms. A new kind of thing that appears only in play belongs in it.
- Particles do not take the scale of their node: the dust drawn ahead hung before the road as two brown panes in the first pictures after the
  loading page. Behind the camera they are not drawn at all (the next first dust: 1,373 ms), so they are now 300 m off, under the ground (39 ms).
- My first version drew the dust 3 m before the camera, and particles ignore the scale of their node: two brown panes for 20 pictures.
  All tests passed; the traffic thread saw it in a picture. After a change to the first pictures, look at the first pictures.

## Open after the morning build of 2026-12-31 (build seven, commit 02424624)
- Measured on the main PC: first hit on a vehicle 18 ms, on a house 16 ms (0.3-0.4 s before). Ultra 1440p, mean / worst 1 %: customs 111/101, Lugano 77/60, Magliaso 68/49.
- One frame of 78 ms at the finish of a race, probably the result page.
- Near trees are missing in the very first picture at Paradiso.
- Slow frames (10 to 29 ms, drawing part of the main thread) within 10 m after a tile border in Lugano. Solved: see "A node whose shader has `instance uniform`s" above.

## Loading after a jump, and the single long step (after build eight)
- Giving things their mesh 30 a frame made the ground and the far view wait too: when the allowance of a frame was used up, `_add_ready`
  stopped for everything. Now the rest of the frame goes to what is not "objects", and collision never waits for it.
- What really made the loading after a jump slow was reading: 4 pieces at once. While the car stands it was made 8 (now 16): Lugano lakeside, headless in the
  cloud, all there after 20 s instead of 34 (build seven 32), the longest frame the same. More time per frame (6 ms for 3) gained nothing.
- The step of 51 to 53 ms at Magliaso with nothing added was the floating origin: every 576 m all 30,000 nodes got a new place in one
  frame (25 to 40 ms headless). It now moves at 1,800 m, or from 576 m on when the car stands.
- `bench.gd` gives the world the speed of the drive; without it the bench would measure the loading of a standing car.
- White patches and floating woods and houses across the lake at Lugano in the first 35 s: the far ground was asked for in the order of
  distance together with the woods and houses. All ground, near and far, now has a `prio` under 500, so `load_now()` waits for it: about
  one second more a jump, and nothing is missing when the player gets the car.
  Looked at in a picture, the mountains were there but bare and brown for some seconds, so the far woods are waited for too: together
  2.4 s headless became 4.4 s a jump. With 16 pieces read at once while the car stands the rest is there 10 s later, before 34 s.
- One drive of build eight on the main PC stopped for good (cause open). Not repeated in the cloud: the world alone along road_mag at 70 and
  140 m/s for 2 x 440 s, the same with a renderer (lavapipe, few frames), the whole game with car, traffic and 45 jumps for 2 x 435 s.
  Three whole games at once need 15 GB and stop for lack of memory: that is the machine, not a lock.
- What the stopped game of the main PC waited for: exe+12cdde7 lies in `RenderingDeviceDriverVulkan::fence_wait`, a `vkWaitForFences` without
  a time limit. So the graphics card, its driver or a hook in between (OBS's was loaded) never reported a picture as done; none of our threads
  wait for each other. To name an address without symbols: find the function's bounds in `.pdata`, disassemble it with objdump and read
  the error texts it refers to.
- `destruction_test --what=rail --spawn=spawn_mezzovico` at 60 km/h is on the edge: the beam bends in 8 pieces and holds, or parts, from one run to
  the next, also with the code of build eight. A "FAILED" there with "rails bent 8" is no fault of the game.
- `git checkout <old> -- <folder>` to compare with old code throws away what is not committed there: commit first.

## Full screen without vertical sync can stop the driver (after build nine)
- On the main PC 11 of 80 starts stopped for good at the start of the drive when a probe had switched to full screen in the running game with the sync
  off, 0 of 40 as a player gets it (full screen from the settings, sync on). OBS's layer made no difference. Two people report the like in
  NVIDIA's forum (topics 69163, 2019, and 354574): waits for a fence that never end around a change of the window on Windows, almost at once
  with IMMEDIATE, next to never with FIFO. Godot's "disabled" is IMMEDIATE. Likely the same thing, not proved.
- `Settings._show_window()` therefore changes the window with the sync on, waits 60 pictures, and then takes mailbox for "No" on NVIDIA
  cards. `--present=immediate` and `--present=hasty` (as before) are there to compare. Tests must go through `Settings.set_option()`:
  setting `get_window().mode` and the sync themselves brings the old way back.
- One frame of 150 ms after the fourth jump on the PC cannot be repeated headless. `--slow=40` (`world/slow_frames.gd`) names in the log what every
  frame over 40 ms was busy with: scripts, physics, drawing, new pipelines, memory of the card.
- With the origin 1.2 km away the dashboard moves 0.15 mm a frame, seen as up to 0.7 pixel. In the view from the seat the origin now moves
  at 830 m, so that no number passes 1,024 m, where the steps of a float double.

## The log was empty after a stop (31.12.2026)

- Godot's release build writes godot.log late: after the game was closed by force the file held nothing. `application/run/flush_stdout_on_print=true`
  writes every line at once, and `world/black_box.gd` notes settings, place, speed and card memory, and says from its own thread when the pictures stand still.
- Godot's own validation (`--gpu-validation`, apt package `vulkan-validationlayers`) reported nothing in a small run at Magliaso (loading, driving, a crash)
  and on 7 km of the A2 with the software renderer. The run at Magliaso ended after the crash stage: night, window change and jump are not checked.
- `--loaders=<n>` limits the pieces read and sent to the card side by side (0: as before). It is only for comparing on the PC: with 1 or 2, loading takes far longer.
- The same with synchronization validation (`VK_LAYER_ENABLES=VK_VALIDATION_FEATURE_ENABLE_SYNCHRONIZATION_VALIDATION_EXT`), 2 km: one kind of message, once a
  frame, SYNC-HAZARD-WRITE-AFTER-WRITE between two vkCmdCopyBuffer of the same frame. Switching the game's parts off one by one: it goes away with the
  HUD's CanvasLayer. So it is 2D drawing, in every frame from the start, and not the loading; two copies out of order can spoil a picture, but are no
  explanation for a card that waits idle. A bare Godot scene without 2D has none. The software renderer has no NVIDIA driver and other timing: this clears the calls, not a race.

## Direct3D 12 instead of Vulkan (31.12.2026)

- First series on the PC (build nine, full screen switched on after the start, V-Sync off): no stop in 40 starts. Vulkan stopped 11 times in 80, but that was build eight.
- `--rendering-driver d3d12` goes before the `--`. The exported Windows game made in the cloud has the driver; the Linux editor has not, so it cannot be tried here.
- Godot's shader baker (`shader_baker/enabled` in the export preset) in the Linux editor holds only the Vulkan part: with `driver.windows="d3d12"` the export
  passes without a word and bakes nothing. Shaders for d3d12 have to be baked by the Windows editor running with d3d12.
- First measures: the first start takes 25 s instead of about 11, and there are more long frames while driving. Cause not yet known: `--slow=25` names them.
- Second series: Vulkan with build nine lost the card 7 times in 47 (also with the RivaTuner and OBS layers off), always after the 50 m mark of the same road and
  with nothing being loaded. Direct3D 12: 0 in 40.
- On that road Godot built about 30 pipelines between 37 and 58 m: the first tree of the near kind, and things that came into view for the first time. ShaderWarmup and the
  loading of a mesh do not cover them: Godot builds the special variant of a program when a thing of that kind is first drawn in the real picture. `DrawAhead.world()` now draws a
  sample of each kind behind the loading page (`--cold=1` leaves it out): 0 pipelines in the first 70 m. That they caused the loss of the card is likely, not proven.
- Count pipelines with `Performance.PIPELINE_COMPILATIONS_*`, also `_SPECIALIZATION`: the slow frames log had left that one out.
- Direct3D 12 aligns every buffer to 64 KB, and Godot makes one per vertex, attribute and index part of each surface: at Lugano 168,000 buffers, 2.4 GB of data that would
  take 11.3 GB (calculated from the meshes, the PC must confirm). Many small meshes are dear there, on Vulkan they are not.

## Export of the rebuilt zones (31.12.2026)
- A slice cut lost the second uv of the shapes (`cdae_cut.py`): the house marks of `house_looks` were gone at every tile border. Found by comparing the
  packages, not by a check: a cut has to give back every column it got.
- 2026-12-31: a workflow of its own for the rebuilt zones (`godot_rebuild.yml`, second drafts of zones and slices) was written and taken out again the same
  night: michi wants no double versions. The houses go through `swap_buildings.yml`, the ground through `ticino_all.yml`, the export reads what those leave.
- The asset numbers of `ticino-zones-swap` change with every swap: a list noted before a run gives 404 after it. Ask `region_plan.py --assets ZONE` right before a download.
- A folder with only one zone whose spawn points are all placeholders (`_mid`, `_pura`, `_magliaso`: ti_1_7) never starts: `zone_index.gd` hides those names, and
  the game waits for ever. For a test picture add a zone with a named spawn, or take the filter out for the run.
- `buried.py` counts road under road too. Where it still shows something after `clean_ground`, look before calling it ground.
- 2026-12-31: the first run with pack version 14 would have made wrong packs: `build_pack.gd` used a class that needs autoloads, and a `--script` run has none
  ("Identifier not found: Driving"). The exporter's tests had not covered a start in a clean clone. `godot_zones.yml` now stops at a script error of the builder.
- A zone made again alone leaves steps at its neighbours: a tile takes its last row of heights from the next tile, so the packs south and west of it hold the old
  ground (ti_0_m1, up to 2.2 m at 12 samples of the joint with ti_0_m2). The joint check says "has another one round itself". Export the neighbours in the
  same run; those named without `@` take the border from the drafts named with it (`draft_zone.py --border-of`).
- The houses of Via Zurigo were plain grey in the game: eight pictures of a new place had no line in `shared/asset_map.json`, so the gate withheld them, and only
  a number at the end of the log said so. Every new place needs its line there; each withheld picture is a `::warning::` now.
- What makes central Lugano heavy (49 tiles round 36_16, all levels, 31.12.2026): 27,800 surfaces with 1.2 GB of data, but 5.9 GB in the 64 KB steps of Direct3D 12; 24,600
  surfaces have under 3,000 corners. The new houses add 7 % (house_looks 327 MB in steps, the hand-made Via Zurigo about 60), so the weight was there before. Joining the
  surfaces of a tile with the same material and draw distance saves only 0.3 of 2.4 GB outside the houses.
- Zones that lie finished on another draft (the four without street photo data) go in with `<zone> @ <draft>` in `zones.txt`; `godot_trial.yml`, which did
  something like it for the tests, is gone.

## Crash with Vulkan, memory with Direct3D 12 (31.12.2026, afternoon)

- Building the pipelines behind the loading page was not the cure: Vulkan lost the card again with it (build 12, Magliaso, just after the 50 m mark, card at 4.2 GB).
  The cause is still open. Direct3D 12 has not failed in any run, so it is the default on Windows; Vulkan is in the menu.
- Measured with Direct3D 12 at Lugano: 16.4 GB on a card of 12, 187 of 2,724 frames over 25 ms. The 64 KB steps of the buffers were right. With `world/levels.gd`
  10.7 GB, 1 of 3,290 frames over 25 ms, and a jump from Lugano to Magliaso takes 4.0 s instead of 8.3.
- Joining meshes that share tile, distance and material would have saved a fifth only: count before rebuilding packs.
- A coarser level that stands in for all finer ones may have the span (0, 0), which `InstanceChunk.apply` took for "has no levels": houses were missing at Lugano.
  `tests/levels_test.tscn` found it. In that test the loading needs real time: with `--fixed-fps` the frames go faster than the disk.
- Whoever looks at the meshes of a tile's nodes must expect none (`c.mesh == null`): the sound of the water stopped there with an error.
- Two full games with pictures at Lugano need more than the container's memory: one after the other, with `root.disable_3d` while they load.
- `tools/build_pack.gd` runs with `--script`, without autoloads: it must not use a class that names one, also not through another class (`Levels` did, by way of `Game`). In a folder
  with old import data the error was printed and the zone still built, so the log was not read to its head: test such a command in a clean clone, and read the first lines of the log.

## Surface textures from Rust (31.12.2026)
- The ground had only a colour, no normal and no roughness. A new texture for each material would have meant 87 zones again; two shared pictures laid by the
  place on the map (`shaders/detail.gdshaderinc`) need no new pack. The place repeats every 384 m, so every size must go into 384.
- Fine relief alone could hardly be seen: 3 mm on a pixel are gone after some metres. What changes the picture from the driver's seat are patches of half a metre
  to three metres and the streaks on walls. Compare whole views, not only the texture.
- Rock drawn as cells with dark clefts looked like paving; tilted broken faces of three sizes look like rock.
- `--script` runs of `build_pack.gd` print "Compilation failed" for itself and then work all the same. Read to the end of the log before calling it broken.
- In the cloud without `mesa-vulkan-drivers` Godot falls back to OpenGL without failing: black houses and no sky. Look for "Forward+" in the first lines.
- Three `jump_test` at once with Vulkan in software need more than 15 GB with Magliaso and Airolo: one was killed for lack of memory. Two fit.

### Roads like michi's target picture (31.12.2026)

- The road was nearly white in the sun because of its material, not of the light: the picture of the asphalt has a mean of 0.24 linear, real asphalt
  0.05-0.12. Agreed: this file's `TONES` own the carriageway (0.085), the pavements thread pavement 0.21, yards 0.165 and kerb 0.30, the graphics
  thread corrects nothing for the road.
- With the road dark, the light wear on it became brown clouds: every pale wear layer needs a tone of its own (blotch, age_old, variation, frayed).
- Against the sun the asphalt stayed white at a flat angle: SPECULAR 0.2 instead of 0.4 for asphalt.
- Chips in the paint are drawn as asphalt on the paint, not cut out: no discard, no second transparent layer, nothing to flicker. The threshold
  softens as a pixel gets as wide as a chip (`marks_left`).
- The picture of `mp_wear_edge` has no opacity in the Magliaso pack (3 pixels above 0 of 131,072), so 86,000 vertices were drawn for nothing. The
  shader now draws that band itself; why the exporter loses the opacity is open.
- Not told apart: an edge with a kerb and one without. The band lies on both; at a kerb it reads as dirt in the gutter, so it is kept narrow.
- Nothing knows where wheels cross the paint: the wear goes by patches of the map.
- `look.tscn` with two cameras 2 cm apart gives a cheap check for flicker (difference of the road's pixels, before and after).

### House fronts (31.12.2026)
Where things are: `shaders/house.gdshaderinc` (plaster of three ages, slabs, bricks, roofs, windows), `beamng/blender/openings.py` and `house_cells.py`
(windows and doors, baked), `game/tools/make_house_textures.py` (puts the pictures together), `export/marks.py` (how high a wall stands over the ground).
- michi's "ma non cambia niente" was about fine grain that ends after 10 m. What is seen from across a street: the tone of the whole house, clouds of
  2 to 8 m, damp at the foot, streaks under the eaves, mended pieces, bare stone. Judge at 20-30 m, in the game.
- A hash of the vertex colour as "which house is this": the vertices get darker towards the ground, so only the ratios of the channels hold.
  An exact hash gave level bands like wood; a smooth one of the ratios works for plaster. For the city's stones it does not: all six STONE tones of
  citta.py gave the same slab, and they differ by under 1 % in hue, less than eight bits show at the dark foot. So the look goes into the
  material's name (`bld_panel_gneiss`, `Surfaces.AGES`); a coarse group of the colour stays for zones already made. Print what each colour of
  the palette gives before believing in variety.
- Another pattern in the same beige is still "all the same": each stone needs its own colour.
- uv2 is dropped when materials are joined into one surface (BUILDER 15): foot and eave read 0 and the walls went brown. They sit in the two free
  bytes of CUSTOM0 now (BUILDER 16, array `marks`), 0 means not known.
- Files of a package changed by hand need new hashes in its manifest, or the pack names materials that it lacks and the houses vanish.
- A variable declared inside `#ifndef BLEND` and used outside broke the blend shaders; the small viewer draws none of them and showed nothing.
  c554db9e and 1299410f were pushed so. `tests/shaders_test.tscn` draws every variant in 20 s: run it after each change of a .gdshaderinc.
- `surface_add` has pictures for the kinds below WALL only; a later kind reads past the end of its arrays and puts bumps on glass.
- The uv of openings carry whole numbers: samplers need `repeat_enable`, or the windows vanish.
- Panes looked smashed from 10 m (in the pictures shown to michi of Caslano): one search through the depth for bars and curtain ended between the two.
  Leaving out what lies behind a bar tore the curtain instead, because the picture does not hold it; choosing bar or pane for each pixel gave the bars teeth
  at 10 m. Now bars, pane and curtain lie in one plane and the filter of the picture keeps the edges smooth. Specks that stay in place when the camera moves
  came from the card's compression (BC7, blocks of 4 x 4): four channels that all jump at one edge. The depth behind the pane, no longer used, is cut off.
  Look at a window at an angle and enlarged, not only at the street.
- Mended pieces as boxes of up to 4 m looked like a wall painted over: half a metre to one and a half, with a ragged edge. Fallen plaster higher up came
  out so small that only its dark rim showed, like black leaves: it stays below 2 m.
- `look.tscn`: cam= counts from the tile where the origin stands, not from the one in --place. A car placed at x = -348 of tile (35, 16) moves it to
  (34, 16), and the camera ends a tile off, under a hill, where the ground seems missing. Give --place its own tile and 0 to 384 (0 to -384 in z).
- Shop windows (`shopwin.gdshaderinc`, 2027-01-01): one quad, two pictures, two reads: the ray goes through the glass to the plane of the things in the
  window and to the box of the room. The pictures hold what one eye at 4 m sees, so the room shifts right when one walks past. The street in the
  glass is computed, because the engine's reflections do not know the houses across; it must be added as light, as a colour it vanishes in the shade.
  A pack made by `shopwins.py` needs a game that has this shader: an older build shows `mp_shop_scene` as plain coloured panes.
  A local variable of an include with the name of a global uniform (`lamps`) is taken for the uniform, without an error: the windows went black by day.
  The small test scene does not declare that uniform and showed nothing wrong; only the game's picture did.
- Light of the shop windows on the pavement (`world/shop_lights.gd`, `shop_light.gdshader`): a box in front of each lit window adds the light of the
  window's rectangle to the ground behind its pixels, by the depth; one draw a tile, no lamp. The renderer does not tell the ground's colour: keep it weak.
  At first nothing showed at Piazza Indipendenza: the pavement there lies 0.4 m over the window's foot, outside the box. The same hid the floor of
  the rooms and cut off wheels and shoes: `shopwins.py` now starts the room at the ground in front of the window.
- Two `look.tscn` at once do not fit in 16 GB with Lugano: one is killed without a word. One after the other, several views and hours in one run.
- A Blender bake of an hour goes with `--keep DIR`, so that a restart of the machine costs one picture and not all.

## Grass and undergrowth (31.12.2026)

- Cost at 2560x1440, Direct3D 12, RTX 4070, without -> with: Magliaso high 121 -> 114 fps, ultra 84 -> 78; Lugano high 120 -> 118, ultra 84 -> 82; in the middle of a dense wood
  high 103 -> 83. The card's memory does not grow: six patches and three bushes, only instances.
- What made it cheap: the second level with one piece a blade (ultra 1.7 -> 0.85 ms), no shadows of bushes beyond 42 m, the second level's mesh from the start where few blades grow.
- Grass must be wide enough to be seen: blades of 6 to 9 mm and lawns of 7 cm vanished in the picture, 10 to 18 mm and 12 cm are right.
- Plants that take their colour from the ground are brown on dead leaves: there the shader uses a green of its own.
- Tests on a user's PC run on a Windows desktop of their own (`CreateDesktop`): nothing is seen, neither mouse nor focus is touched, and the frame times are the same.

## A white glow from a blade too small to be seen (31.12.2026)
- With the grass, one spot of 2 x 2 black pixels with a big white glow stood on a house wall at Magliaso (cloud, MSAA 4x; not without MSAA, not without grass).
  Blades that have shrunk to almost nothing were still drawn. Limits on colour and normal in the fragment part did not cure it; hiding blades under
  1.2 cm in the vertex part did. Whether a real card shows it is not known. Look for pure black pixels in test pictures by a script: the eye takes the glow for a lamp.

## Camera, smoke, wet road, mirror (31.12.2026)
- Auto exposure with the engine's default limits (0 to 8 times) made the whole picture white: after `disable_3d` its first measure is of nothing. The limits must be
  near the usual brightness of the hour (`Daylight.EYE_OPEN`, `EYE_CLOSED`); the usual brightness was measured with a linear tonemapper, from 0.8 by day to 0.015 at night.
- A compositor effect or camera attributes of the WorldEnvironment also act on every other viewport of the same world. The lake's camera has an empty `Compositor` and attributes of its own;
  otherwise the motion blur takes the lake's camera for the last place of the main one.
- A mirrored camera has a mirrored basis, which turns all faces inside out. Mirrored and then turned over (`m * basis * m`, m = scale (1, -1, 1)) it is a proper one, and the picture stands on its head.
  From under the water the ground shows its back and is not drawn, so no clipping plane was needed; the water itself has to go to a layer of its own.
- The lakes are the meshes named `gen.water`; the first try took them for the rivers, and the mirror never came on. `draws` in the line of `look.gd` tells: with the mirror it nearly doubles.
- `MAIN_CAM_INV_VIEW_MATRIX` exists only in vertex(). `--import` prints shader errors: run it after every change of an include.
- Noise on a small puff of smoke vanished: the picture had less than one feature per puff. Choose the size by what is seen, not by metres.
- Tried and taken out: bounced light from a small picture of the ground from above, smeared and read by walls. Against the same view without it the mean change was 1 to 3 of 255 levels, since the sky
  shader already gives the ground's mean light from below; and it drew some 1,700 things once more every 14 m. SSIL stays.
- Ray tracing asks for Vulkan now. The game starts with Direct3D 12, where ray queries were never tried: the menu says so and nothing is created. `--rays=1` lets it try.
- A wait loop with `jobs -r | grep` in a pipeline sees no jobs (a subshell) and ended at once, and the shell took the game with it.

## Shadows under a closed sky, dark under cars, planters (31.12.2026)
- michi's picture of Agno: the shadows of the signs seemed cut off from their poles. Enlarged, the pole's shadow was there, down to its foot, but thin and pale (closed sky). Not a bias or a split:
  look at the enlarged picture before turning those. The fault was a sharp shadow and a glint of the sun under a closed sky: now `shadow_opacity`, `shadow_blur` and `light_specular` follow the clouds.
- Pale shadows showed the cars floating. SSAO does not see what is behind the bumper; a dark sheet with soft edges lies under every car (`world/car_shade.gd`, also a surface of the traffic's models).
  0.65 dark with a 0.42 m edge was not to be seen from the driver's camera; 0.92 with 0.8 m is right.
- The green eggs in the planters are part of the packages' prop mesh. `world/pot_plants.gd` changes the mesh in place, so that all that goes by its path (solids, breaking) still works.
- The tile of a place is not in the zone one thinks: (25, 16) is not in Lugano's pack alone, and a jump there waits for ever with the loading page. Test such a place with both zones.
- A `--script` file must not name classes that use autoloads (`NearSolids`, `PotPlants`): it does not compile, and the running game then prints errors without end. Load them by path, and send the output to a file.
- 2026-12-31, one surface for many materials (BUILDER 15): central Lugano (49 tiles) had 19,938 draws in the finest level and 28,120 surfaces, whose buffers take 5.97 GB
  in the 64 KB steps of Direct3D 12 for 1.23 GB of data. With texture arrays: 9,121 draws, 15,726 surfaces, 3.83 GB. A surface may have one set of pictures of its
  own beside the arrays: that alone saves nearly all that arrays for each zone would (counted: 15,400 surfaces against 14,400), so there are only arrays common to all.
- A headless Godot has a dummy renderer: a `Texture2DArray` saved with `ResourceSaver` is empty (185 bytes) and loads with "img.is_null()". `texture_arrays.gd` writes
  Godot's own `.ctexarray` by hand. In the project folder a `--textures-apart` build leaves grey arrays: the pictures come only from `pack_textures.gd`.
- `Surfaces` cannot be used in the pack builder (it names the autoload `Graphics`): the kinds of surface are filled into the table by the game.
- `compress()` picks BC1 or BC3 by looking at the picture: layers of one array need `compress_from_channels()`.

## The fighter (31.12.2026)
- It is the car's own rigid body with other shapes and another step (`Car.wings`), not a second player object: map, origin, traffic, sounds of the place and damage signals follow
  one body, and the cars' code has one line more.
- Fly-by-wire (the stick asks for g and a rate of roll, the angular velocity is set) was stable at the first run. A model with moments of rudders was not tried: it needs tuning at
  every speed, and a keyboard cannot fly it.
- Beyond the installed zones there is no ground for rays or for `height_at`: the assist let it sink to -1,334 m. `JetFlight.no_ground` keeps the last known height as the floor there.
- Parked, it crept 33 cm a second: the idle thrust against a brake that only works with speed. No thrust while it is parked, and a much stiffer brake.
- First landing: the flare was so long (sink a fifth of the height a second from 30 m) that it ran over the end of the runway. Now from 12 m, twice as fast: touches with 0.8 m/s, stops within the runway.
- Loading at 900 km/h: the collision ground must be asked for in the direction of flight, 4 s ahead; 3 x 3 tiles round the jet are too late. Along the
  straight line only, a tight turn came to a tile whose ground was not ready half a second before (42 to 93 frames of 4,300): `World.turning` asks along the bend too, then 0. The ring of houses (6) and of trees (4) must be there
  at any height, because the far view leaves these tiles empty; only the smaller rings can go.
- A recording can be useless though it is loud and clean to look at: the F-35B's video has nine samples of ten cut off at the top. Count the samples above 0.95 before cutting a loop from it.
  The roar comes from two seconds each of two low passes of a Draken, evened out and laid over each other.
- `load()` of its files while the map loads could wait for ever: they are asked for with `load_threaded_request` and waited for frame by frame (`Jet.fetch`).
- Pictures with the software renderer: `render_loop_enabled = false` from before the first place is loaded, or changing Graphics after it, stops the loading. Only after `ready_to_drive`; and the jet must
  be held while `load_now` runs, for it flies out of the zone in the test's fast clock. The second jump of a run can hang there: one picture in the air a run.
- With anti-aliasing "Nessuno" or "FXAA" the motion blur prints "CAN_COPY_TO_BIT" at every frame and does nothing (`blur_effect.gd`, the resolved picture of a scene without MSAA cannot be
  copied to). Seen in the pictures of the jet, not from it, not repaired here.

### Its cannon and the cars that go up (2.1.2027)
- Far from the jet nothing has a body: `World.aim` loads ground and houses at the place aimed at, and the traffic hands out copies of all drawn cars while somebody can shoot (`Traffic.everyone`).
  A car that is hit gets its body at that moment. Where no ground is loaded its body is held still (`Wreck.hangs`), or it falls through the map.
- The shared smoke shader draws only puffs nearer than the car (`car_at`), so the smoke of an explosion vanished: explosions use `jet_fire.gdshader` with `glow` 0.
- First wrecks flew 25 m up and 60 m along the road: three rounds and their own tank each pushed them. The upward speed is capped (`UP_MOST`), its own blast leaves a wreck alone, and it loses half its speed.
- A tracer as wide as its tip's distance asks for was a white beam over the whole view from the nose: the width goes by the end that is nearest to the eye, and the end stays well ahead.
- Fire over a blue sky turned pink: weak red light over blue. The cool rim glows less (power 2.6) and has no blue in it.
- In `--fixed-fps` tests the game runs faster than the map loads and holds the jet: count only steps in which it is not frozen, or no round is ever fired.
- Pictures of particles need drawn frames: 30 frames a second with the software renderer took minutes, 10 to 15 are enough.
- With `Destruction.explode`: houses 300 to 1,500 m away get holes (`jet_test --only=house`, with `--max-fps 100`, not `--fixed-fps`: walls get their bodies by the clock, and in fast time
  the rounds fly through the house into the ground). No picture over 20 ms headless when the test runs alone; beside two other tests 30 pictures were over 33 ms: measure alone.
- michi, build 41: square made smoke and nothing on the pad fired. `user://controls.cfg` holds every action once one key was changed, so the old smoke button won over the new default, and the cannon,
  new, kept clear of it. Tests had only run without a file. Now the file also holds the defaults of its time: what equals them is renewed, what the player chose stays. A changed default needs no more
  than `ACTIONS`; `tests/controls_test.tscn` reads files of older versions.
- A search-only run of the recordings workflow overwrites `sources.json` of the draft release: the run that fetches must list every file again.

## Daylight after free photos of Lugano (31.12.2026)

- michi's screenshots of build eleven: road 163 to 171 of 255, shadows with four times more blue than red and only 1/16 of the sun's
  light. Causes: asphalt twice too light (material), exposure for that asphalt, and shadows lit by nothing but the blue sky. In a
  street about half of what lights a shadow comes from sunlit ground and walls: `FILL` in `daylight.gd` gives it, for nothing.
- Measured in about 240 free photos (Mapillary, CC BY-SA; the draft releases `foto-*` already hold them, no new workflow needed;
  only the numbers are used): asphalt in the sun 137 to 176, in the shade 49 to 64, sun : shade 5 to 9, shadow blue : red 0.8 to 1.4
  (linear), sky brighter than the asphalt. Now, for grey cards: 0.12 in the sun 142, in the shade 50, 0.5 in the sun 212.
- The numbers are agreed: the carriageway's own tone (0.085) is set in `surfaces.gd` only, the light here only. No second correction.
- With less exposure the sky became too dark and clouds grey. By day under an open sky the shader counts the light scattered many
  times fully (`clear`), and lit clouds are 2.9 times brighter than before. Under a closed sky and at night `clear` is 0.
- Ice clouds: one painted layer. First try looked like contour lines (bent by a noise with fine detail), second like zigzags (bent by a
  coarse mip level, whose straight pieces show). Bend with sines of whole periods. The pattern must close at `PATTERN`: whole factors only.
- The first ice clouds in the game looked like short brush strokes with dotted patches. Now the threads are a noise pulled sixteen
  times longer than wide when it is made (not in the shader, where the skewed look-up showed as dots), over wide regions, no flakes.
- A white glare at the horizon: the brighter clouds were multiplied after the haze in front of them was mixed in. Light the cloud
  first, then mix the haze.
- Dusk after the dark asphalt: build 23 had the road and the shaded side nearly black at sunset, though the exposure there had been
  raised by a quarter. The road reflects almost three times less than before, and under a low sun only the sky lights it. More exposure
  only bleaches the sky; `DUSK_LIFT` gives light to the shade itself (ambient colour, no cost). `sky.tscn` now has a wall that hides
  the low sun: road in its shadow 29 before and 54 now at 20:42, 23 and 41 at 21:36; 16:30 the same, 23:30 16 and 19.
- `sky.gd` first saved its weather among the player's settings, and the next picture of a place came without clouds: `set_option(.., false)`.
- `tests/sky.tscn` shows the sky alone in 15 s; the same change judged in a town takes 5 minutes.
- `look.gd` at a heavy place ran out of time: after the loading screen the 3D view is drawn again, 3 s a frame without a card, 100 frames of
  waiting. `RenderingServer.render_loop_enabled = false` while things only load. The packs of `godot-ticino-14` also need
  `<zone>_textures.zip` made into `textures_0.pck` by `tools/pack_textures.gd`, or materials miss their pictures.
- A merge of another thread's branch by its name brought work marked "do not merge": merge the commit that was named, not the branch.


## Many small pieces: the count in the middle of Lugano (31.12.2026, evening)
- Tile (36, 16), Ultra: 16,270 draws, 8,560 for the picture and 7,710 for the shadows; Direct3D 12 gives every buffer 64 KB steps, so 1.2 GB of meshes took 6.7 GB. Steps, each counted:
  things beyond their end leave the card (5.6 to 3.7 GB at the lakeside, on the PC 9,967 to 8,100 MB and 55 to 69 fps at the slow place); many materials in one surface
  (BUILDER 15: 9,590 draws); shadows only of what is high enough to show one from here (`world/casters.gd`: 8,100 draws).
- A count by hiding one kind of thing after the other needs a camera that stands still from the first count on: the first table was wrong by 2,000 draws, the camera had been changed after the baseline.
- `jump_test` seemed to hang after the jet: the loading page gives the 3D picture back when it ends, and the software renderer then drew every frame for 4 s. The test now switches it off in every frame.
- Three starts with a new zone beside an old one whose pictures were not there stopped for ever with "24 running, 0 reading": a script error in `_zone_shader` leaves the job without an end. A material that cannot
  be read is skipped now. "Running" without reading or waiting threads in gdb means: look for SCRIPT ERROR first.
- `patch` is a word of GLSL: do not name a varying or a parameter so.
- A mask for the motion blur as a box round the car keeps the ground in it sharp. Now the box of the body alone, from the sills up, and the four wheels.
- Dither in screen pixels over a band of 300 m is a pattern of dots from the air. What changes over far away does so in squares of 12 m of the map (`fade_patch`), both sides with the same numbers.

### A house that had left the card crashed the game (31.12.2026, builds 20 to 22)

- Build 22 closed itself on the PC (0xc0000005) when the car leapt back 680 m to where it had been. `Destruction` keeps a holder for every
  mesh that can break; `Levels` meanwhile took the mesh off the node (`mesh = null`); back at once, `Holder.read()` asked it for its path.
  The debug engine prints a script error there, **the released engine crashes**. The change of the tall grass in the same picture had nothing to do with it.
- Now a holder whose mesh is away is left out until `Levels.came` tells that it is back, it keeps its box, and gets its holes again.
  Found beside it: `Levels._take` and `_cover` could touch nodes of a tile that is being freed a few nodes a frame.
- Our tests had not seen it: they jump far away (everything is loaded anew) or drive on. `tests/grass_leap_test.tscn` goes 680 m away, waits
  up to 400 frames so that the fine levels go, and leaps back; it showed the error within 30 leaps. After every change of streaming run it, and search every test's log for `SCRIPT ERROR`.
- `tests/fast_test.tscn`: 400 km/h along a lane, by the clock: road under the car and a second ahead at every step (5.9 km, 31.12.2026).

### What the scripts cost while driving (31.12.2026)

- The PC showed that in Lugano the processor is the limit, not the card. `tests/frame_cost.gd` calls every script of the game with a clock while the car is
  carried 1.2 km (40 m up, or it breaks houses all the way and that is measured). Traffic is almost nothing (its thinking is on a thread of its own).
- The largest was `Destruction`, 1.25 ms in **each** of 120 physics steps a second: `Breaking._signs` looked at every small sign of nine tiles in every step.
  Now signs are in squares of 16 m, only meshes round the car are asked, a new tile's children are looked at for 0.2 ms a step, and the box of a collision body is
  worked out by the worker that makes the body. 0.22 ms, longest 3 instead of 7.
- Entering a tile: taking over the far view (2 ms) and letting old tiles go (up to 4 ms) were in the same picture; now one after the other, and `FarView` tells the renderer only what changed.
- `Performance.TIME_PHYSICS_PROCESS` and `TIME_PROCESS` are the **worst of the last second**, not the last frame, and TIME_PROCESS has the drawing in it: "script 31 ms" from the PC was
  mostly not scripts. `--slow=<ms>` now splits every long picture into physics scripts, physics server, scripts, sync, draw and rest.
- The released engine can be tried in the cloud: export the Linux preset with `run/main_scene` set to a test and `tests/*` not excluded. `--main-pack` and `--script` are refused by export templates.
  There build 22's code died at leap 27 with `--metres=1300`; 680 m is too near for the fine levels to leave at every quality.

- Ray tracing with packs of many materials (found by the textures thread, 31.12.2026): `ray_tracing.gd` typed the picture arrays `Texture2DArray`; arrays from a pack are `CompressedTexture2DArray`,
  whose common base is `TextureLayered`, and none of them has `get_mipmap_count()`: ask `RenderingDevice.texture_get_format()`. 45 array pictures copied in central Lugano (BUILDER 15) without a
  script error; the traced picture itself has not been looked at.
- 31.12.2026: the licence check of the repository had not been run on the game branch for a day: 112 files without a line in `godot/CREDITS.md`, all of known origin
  (some lines named a folder, and the check wants a pattern such as `folder/*`). `godot/game/tools/build_windows.sh` runs it before each build and stops.

### Breaking a wall without a long picture (31.12.2026)

- The PC's longest pictures in Lugano came from a test drive that went in a straight line **through houses**. On a lane (`fast_test --carry=1 --box=33,14,37,18 --kmh=90`) no wall
  breaks and almost no picture is long. Before measuring speed look at "walls broken" in the lines of `--slow=<ms>`; the word `each` there names every script and part that took time.
- Cutting a mesh copied the whole mesh for every triangle: a packed array that two variables hold is copied at the next write. Take it out (`a[i] = null`), write, put it back, **and let go of the
  local variable** before calling something that writes to it again (the first repair forgot that).
- `MeshCut` now asks the box of each of the six prisms and the planes before it takes a triangle apart, cuts a mesh in pieces of 2 ms (after each triangle the arrays are whole), and a body keeps
  three corners per triangle, so its shape takes the list as it is. The room behind the hole looks its house's triangles up once and is built in a later frame.
  Counted in the cloud: the rest of a blow 6 to 10 ms a frame before, 2 to 3 ms now. The physics step of the blow is still 8 to 9 ms there, half of it Jolt building the new bodies.
- Shader of many materials: nested `?:` with `textureGrad` became real branches with `texture()` (the picture's number is flat, so the derivatives are right), and shadows of solid things no
  longer read the table. Same three groups of houses drawn by both: mean difference 0.1 to 0.2 of 255, only the mip level of single pixels. The gain on the card is not measured yet.
- A whole Lugano view takes the software renderer more than 7 minutes. To compare a shader load one or two packs and draw single meshes with a lamp: 15 s. Load only the zone that is looked at, or memory runs out.

### New houses: count what is in view, not what is in the zone (31.12.2026)

- The house parts of Lugano grew from 5.9 to 17.7 million triangles, and we expected the card to suffer. That is the sum over the whole zone; the parts have three levels (75, 130 and 600 m).
  `tests/view_count.tscn` counts what the distances let through at a place: tile (36, 16) 26.3 million triangles before (old zone, surfaces not merged), 26.6 with the new houses; at the place in Lugano with the most new house
  parts, tile (40, 20), 26.1 and 26.6. A third of it is far trees, 8.7 million. Nothing to simplify for the triangles; the shader of the fronts is what the PC has to measure.
- Two wrong counts first: moving the car without `jump_to` leaves `world.focus` where it was, so the tiles of another place were counted; and the trial pack of central Lugano was compared with a whole zone.

### Which pass of the card is slower? (31.12.2026)

- BUILDER 15 costs 0.6 ms of card time in central Lugano with a third fewer draws; the lighter shader (branches, no table in shadows) changed nothing on the PC.
  Counted for the 5,479 meshes that are in view with both: triangles and corners are the same; only the second vertex buffer grows (106 to 141 MB: CUSTOM0, 4 bytes a corner, and
  colours and tangents that only one of the merged materials needs). So neither culling nor geometry explains it by itself.
- Godot's own switch `--gpu-profile` (before the `--`, works in the released engine too) prints once a second how long each pass took: depth pre-pass, shadows, opaque, transparent. Its "total" is
  another frame's: use the lines. Compare two packs with it before changing a shader again.
- `--slow=<ms>` costs time itself: it says who took it, not how fast the game is. Measure speed without it.
- Answer from the PC (build 27, pack 14 to 15, card ms): opaque pass 3.0 to 3.6, depth pre-pass 2.4 to 2.8, transparent 1.2 to 1.3, shadows the same, SSAO 0.97 to 0.53. SSAO itself is right with 15: its picture and
  the normals of three meshes, drawn with both packs, are the same; so the card probably books a part of the depth pass on it (the two together are 3.4 in both), and what is lost is the opaque pass.
- So now only the row goes from the corners to the pixels, and the pixels read the table (`LATE` in `world.gdshaderinc`). Fifteen numbers a corner less, in the depth pass too. Same picture. On the PC (build 29): opaque pass 3.62 to 3.13 ms, 73 to 77 fps at (36, 16); choosing between the arrays costs nothing.
  `--many=early` is the old way, `--many=small` takes every picture from one array (wrong pictures) and so shows what the choice between arrays costs.

### Several walls in one picture (31.12.2026)

- The PC showed 77 to 95 ms with 4 to 8 walls in **one** picture: a long picture asks for up to 12 physics steps in the next, and each of them meets another wall. While walls break at most 3 steps a picture are done now
  (half a second after each wall; the game then runs a little slow below 40 fps).
- A wall's cost was the collision: cells of 64 m with a thousand triangles that Jolt makes anew after each cut. The worker now takes a cell apart in parts of 16 m (`MeshCut.index_apart`, `Destruction._apart`), what lies flat stays
  one part, or wheels would feel joints; and a body gets a hole with six planes instead of thirteen. Counted in the cloud, step of the blow: 8.5 to 5.5 ms.
- On the PC (build 29) the longest picture with walls broken went from 85 and 95 ms to 52 and 45, with at most 4 walls.
- **The count itself made long pictures** (1.1.2027): the PC's outer clock saw 55 to 84 ms that no `slow:` line named. `SlowFrames` looked through the whole tree for new scripts every 120 pictures, 43 to 65 ms in
  the cloud, and set its clock anew afterwards, so it left itself out. Now nodes are noted when they come, and its own time is a part of every line (`own`, at most 0.6 ms). A measuring tool must count itself.
- Cells in parts (1.1.2027): some parts had only triangles without an area; Jolt leaves those out and then refuses the empty shape with an error, 20 to 50 times in a drive. Such triangles are dropped now
  (`MeshCut.NO_AREA`). It was found because all `^ERROR:` lines of the test logs were counted, not only `SCRIPT ERROR`: do that after every change of collision. The same count showed 610 complaints about negative boxes
  of flat signs, which are left out of the squares now (they never broke).
- A wall breaks (1.1.2027, `--slow=9` with `destruction_test --kmh=90`, in the cloud): the step that breaks one took about 6 ms and now takes 3.5. What it was: starting four Ogg sounds 1.5 ms (0.5 ms each; `Sound` keeps
  the sounds of blows decoded, 0.01 to 0.08 ms), asking thousands of holders for their box 1 ms twice (`Destruction._near`: squares of 32 m), the lamps and panes that follow the metal and the 22 bodies of the rubble in one
  step (now over the next pictures). First try that did not help: to ask every holder once more cheaply made `_what` slower (0.4 to 1.1 ms), because the old loop stopped at the first wall it found.
- `--slow` headless shows 3 to 5 ms of `rest` in every picture, also with `--max-fps 0`, in a drive without walls too: nothing of ours is in it. The 12 ms on the PC are not found here.
- `--traffic=0` switched the traffic on (only "is it given" was asked): an option that takes a number must read the number.

## Night after photos of real roads (1.1.2027)

michi sent four night photos (Cappella Agnuzzo twice, Magliaso - Ponte Tresa, Madonna del Piano). What they have and the game had not:
rows of tall lamps with a cone each in damp air, black beyond the light, a sky brown-red from the towns, a road that shines a little,
paint that throws the headlights back, lit petrol signs, fog in banks that takes the colour of every lamp.

- The lamps were missing in the map, not in the game: see `road_lamps` in `luci_e_suoni.md`. Look at the map's data first.
- The old night was blue because of two things: the night colour of the sky (0.010, 0.014, 0.026) and a moon of 0.085. Now brown near
  the horizon, and a moon of 0.035.
- A cone for every lamp costs no light and no draw: it is drawn by the halo's own quad (`lamp_halo.gdshader`), in metres round the head.
  Near the car the engine's volumetric fog draws the real one from the pool of lights, and the painted one steps back (`fog_near`).
- Volumetric fog in banks: `fog_banks.gdshader`, one FogVolume of the whole world. Density 0.06 inside a bank hid a road at 60 m and made one
  orange wall of the picture; 0.022 leaves banks. On a test scene without a bank near the camera 0.06 had looked right: judge on the map.
- By day the fog has no light but the sun's, so it turns far hills grey. Under 0.0006 by day it only shows beams.
- `Game.option("list")` cuts at the second "=": a list with options in it must be read from the arguments (as sky.gd does).
- The night test scene without a map (`tests/night.tscn`) takes 20 s for four pictures; a picture of the map of zone ti_0_0 takes 7 minutes here
  even with everything at its lowest (`--view=0 --detail=0 --reach=420`). Two of them at once do not fit in 15 GB.
- Lights of far villages: a third of the register's buildings as points, one draw for 9 km (`far_lights.gd`). The register has no
  heights: the nearest road of the traffic net gives one.
- Tyre smoke as ray-marched puffs: with an opacity of 9 per puff they were solid white balls; 260 thin puffs a wheel gave a fine cloud in a
  slide, but in a burnout on the spot they hid the whole car as one flat grey wall, and 500 pictures over each other cost far too much.
  Now 100 a wheel (half of them when standing), one look at the fine noise a ray, and puffs within 6.5 m of the eye fade out. Judge a slide
  from the side a second into it, and a burnout after 2.5 s from behind: a picture at the first moment says nothing.
- The map's sodium colour (1, 0.615, 0.344) is made for BeamNG's lights; Godot reads it as sRGB and it came out salmon. `NightLights.tint`
  makes it amber, judged beside a photo.
- Two runs of the map at once were killed for lack of memory again, 7 GB each. One at a time, also when one of them is "small".
- With thick fog at night the clouds stood in the sky as dark cut-out holes: the engine's fog brightened the air behind them, not them. The
  sky's `veil` now hides clouds and stars by the level of the fog. Look at every level of an option, not only at the one that is tuned.
- A value set after it was sent to the shader (`spread` of the tyre smoke) had no effect; the look was tuned without it, so it is gone.
- **The first run on a real card** (1.1.2027, build 32): what looked right 45 m before a traffic light filled the picture with a red cloud near it.
  Lights with much volumetric fog energy must be looked at from 10 m too. Traffic lights now put no light into the fog: the glow is a drawn
  picture of 1.3 m, the road gets a weak light with much `light_specular` (a mirror image and hardly any red on the stones), one a pole.
- Night cost: the moon cast shadows as the sun does (everything drawn four more times) though nobody sees them; two headlights with shadows drew
  what is around the car twice. Now the moon has none, and both headlights are one light with a picture of a dipped beam (`NightLights.beam`).
  A projector picture only shows while the light has shadows.
- The engine's volumetric fog costs the same however thin it is. The level "Leggera" has it only by day now; at night the painted glow is enough.
- White discs on a wall just before the car: light grows without end near its source. The light gets weaker with the distance of what a ray
  ahead hits, and it falls off with 0.7 instead of 1.
- A burnout on the spot for 5 s took 25 ms on the PC and hid the car. Now there are fewer, smaller and shorter puffs when the car stands, fewer
  steps for a puff that fills the picture, none within 1.6 m of the eye, and those between the eye and the car are thinner. A picture of it needs
  drawn frames all the way (particles stand still in `--blind` ones): `--fixed-fps 12 --frames=66 --blind=3`.
- **The dipped beam hardly lit the road** on the PC (build 34): from the true height of the lamps, 0.66 m, the light only grazes the asphalt while
  walls get it all. The light stands at 1.45 m now and its picture is darker close to the car, so that the road is even from 3 to 40 m.
- High beam (L, cross right; the right stick moves the view since 1.1.2027): the same light with a second picture, 170 m instead of 75. Near the car the road must stay as with the dipped beam,
  so the picture is divided by the higher power there. An axis as a switch needs its own latch (`Game._stick`), and the pedals of a steering wheel
  rest at the end of such an axis: only known gamepads count.
- **A white house in the high beam was a glowing shape without windows** (PC, build 36). The road at 100 m gets the light at less than one degree, a
  wall at 50 m gets sixty times as much, so no strength and no picture of the beam suits both. `headlight.gdshaderinc` works out how much light of the
  high beam a place gets and lowers the colour of what stands upright there (walls, poles, trunks); the ground stays as it was. It must follow the
  light's own numbers (range, both fall-offs): without the fall-off to the edge of the cone the kerbs got too dark.
- From the driver's seat the left windscreen pillar was the brightest thing at night. Neither the engine's sky light nor the moon without shadows
  nor the light behind the car knows that there is a roof: the pale lining got all of it. `CarBody.INSIDE` darkens what lies in the cabin while
  the lamps are on. Look at every light change from the driver's seat too (`tests/look`, `eye=2`).
- **Red and white bands over a dry road** (PC, build 35, clear night, roads "Asciutte"): the level "A banchi" made every road a third wet, and the
  lights of signals and lamps had a strong mirror image at all times. `Daylight.wet` holds how wet the roads are, the mirror image goes with it,
  and only thick fog makes them damp by itself. Judge a light on the road with each value of the option "Strade".
- The grit along the kerbs was black folded flakes at night: its relief is made for the high sun, lamps and headlights come in low. A third of it, for
  the grit alone, changed nothing one could see on the PC (build 36), and with dry roads (the dew had smoothed them) asphalt and pavement turned as
  rough. `surface_read` now gives the ground half its relief while the lamps are on, gravel a seventh. Look at the ground from 1 m at night.
- A light without a lamp to it (`_back`) needs `light_specular` 0: it was a pale spot in the glass of the dials.
- The grey mirrors are no matter of light: they are polished metal and the engine has only the sky to show in them.


## A zone of a draft with more forest types than the base (2027-01-01)

`draft_zone.py` cuts a finished zone with the plan of the branch, the base comes from the last `ticino_all`. The squares gave the plan 21 new forest
types: the trees of the new Lugano had numbers the base's `stream.json` does not have, and the export stopped with an IndexError. The local trials had
worked because their script wrote the new list by hand. `draft_zone.py --base` writes the list, the item data and the shapes before the base now.

`calm_lines` takes scraps of yards away first; in ti_m2_3 they were all a road shape had, and the next part stopped at a shape without faces. A step
with several parts has to take the empty result of the part before.

## Far pavements without kerb stones (2027-01-01)

`stone_kerbs` writes two levels, and the plain one still has every stone and face: 2.1 million triangles in Lugano, 1.5 million of them kerbs, drawn up
to 1,500 m (the old pavements had 0.4 million beyond 1,200 m, but 2 million before). `shapes.convert` adds a third level in the export: from 300 m on
only the asphalt of the pavements, 0.6 million. The zones stay as they are.
- The light of a traffic signal shone to all sides (an OmniLight of 11 m): standing beside one, the road, the mast and the corner of the house
  were red (Lugano, tile (36, 16)). Now it is a narrow light down the road to who comes, and it fades when the camera is beside or behind the lamp
  and within about 25 m: a wet road mirrors what is far ahead, not what stands next to the car.
- After a merge with new `class_name` scripts run `godot --headless --import` first, or every test hangs on "not declared in the current scope".
- **The six `world_*_many` shaders of BUILDER 15 and 16 were not kept by `World._kept`** (builds 21 to 34). `DrawAhead` frees them after 20 pictures;
  who then jumps from a zone without them to one with them loads them anew on a worker. A jump to Lugano stood still for ever, 2 times of 2,
  "24 running, 17 reading": one loading thread held a shader's lock and waited for its compilation, the other three waited for that lock, and no
  thread was left to compile. Adding them to `ShaderWarmup` alone did not help, it frees them too. Read with gdb: `x/4dw <mutex>` gives the
  thread that owns a lock, and the texts the stack of a worker points to (UTF-32) name the file it loads, without symbols of the engine.
  `shaders_test` now names every `world_` shader that is not both drawn first and kept.
- Headlights that light the wall and not the road: from the real 0.66 m the light only grazes the asphalt (at 20 m it gets 1/30 of what a wall gets).
  The one light stands at 1.45 m now, its picture is bent to match, and the ray that dims it before a wall still starts at 0.7 m. A weak light
  behind the car stands for what the lit road gives back: a dark car was a black hole.
- Smoke behind a rear window: a puff is a flat picture through its middle, and one by the wheel went through the seats. The shader now leaves
  out what lies in the car's box.
- `traffic_test --hit=1` can fail on the soft hit ("1.6 m/s: a body of the physics") when other tests run beside it: the car that is to be hit drove
  off in all four tries. Run it alone before looking for a fault (1.1.2027: failed once among three, then passed 3 of 3 alone).

## The pages of a new step need a licence line too (2027-01-01)

`sign_names` writes pages of its own (`t_shop_names*`); they had no line in `shared/asset_map.json`, so both trial packs of Lugano lost the pictures of
all boards of the generated shops. The run was green and the 18 warnings stood in its log, unread. After a pack run read the warnings
(`no licence entry`, "textures withheld" has to be 0), not only the result. Names in the finished zones without a line can be found beforehand from the
lists of the zips (zipremote); only `art/shapes` counts, the pictures of the terrain are not used.
A new line there can name a script that `shared/assets/tests` does not know yet (READS): `godot_zones.yml` runs `godot/export/tests shared`, so run
exactly that before a push, not `shared/tests` alone.

## The round of 2027-01-01 (pack version 16)

All 87 zones with the new houses, pavements, squares, invented brands and the rooms behind the shop windows: 48.6 GB of packs, 2 h 20 min with ten jobs side
by side (1 h 30 min before; `shopwins.py` reads the signs of every zone). 69.1 million things, 6354 tiles compared across the joints, 0 problems, no picture
withheld. `ti_1_0` alone takes 40 minutes.
- After the cloud machine has been restarted the first read of a file comes at 45 MB/s, the second at 1.6 GB/s (1.1.2027). The first exported start with a set
  of packs then takes over a minute, which looked like a hang (three starts at once, not one in 45 s; 87 good ones after it). Read the packs once
  (`cat *.pck > /dev/null`) before timing a start.
- Ticino-Drive gets a copy of the game project with `shared/ticino_drive.py`; change things here, never there.

## The view moved by hand (2027-01-01)

- The mouse is held while driving (`MOUSE_MODE_CAPTURED`), not only hidden: a hidden pointer stops at the edge of the screen. Whatever shows buttons
  over the drive must set it to visible and give it back with `Settings.hide_mouse()`; the result of a race never did.
- The result panel of a race is "visible" before the first race, only its layer is not: asking the panel alone left the pointer free after every menu.
- The axis numbers of the right stick are the pedals of some steering wheels, which rest at an end: `Controls.take_look` reads axes only from known gamepads.
- A default button that moves to another action needs a step for the choices kept in `user://controls.cfg` (`Controls._free_right_stick`): that file
  holds every action, so the new defaults alone reach nobody who has ever changed a key.
- `--headless` cannot hold the mouse. Under `xvfb-run` the first shaders take three minutes with Vulkan in software; `--rendering-method gl_compatibility`
  needs seconds and is enough for a test without pictures.

## Daylight after the owner's target pictures of Lugano (2027-01-01)

Common view: `tests/look.tscn --car=sportiva --place=36,16,197.5,275.0,-264.2,-82`, hours `time=1` and `time=2`. Compare numbers of the same fields
(sunlit pavement, white wall, asphalt, hill), not impressions.
- The flat look had a cause outside the shaders: the day was fixed in June, with the sun 46 to 67 degrees high from morning to afternoon. It is the
  middle of September now (`Daylight.day`), with long shadows at two of the three day hours.
- "Everything is grey at noon" was the film curve: AgX keeps white for 16 times the middle, so a white wall in the sun ended at 180 of 255. By day
  `tonemap_agx_white` is 4.5, and the exposure went up with it. At night it stays, or the lamps burn out.
- The veil over hills and park trees at noon was the fog option "A banchi": its banks kept a tenth of their density by day.
- A crown of leaf cards is closed for the sun, its shadow one blob. `sun_gap` in `tree.gdshaderinc` leaves boughs out of the shadow pass, the
  same rays of the sun for all trees of a 32 m field: with gaps of their own each tree fills those of the other. It draws less, not more.
- The car had only the sky to mirror. `CarMirror` gives it a reflection probe of its own. With it the paint needs less metal (0.22): with 0.55 it was
  black beside dark houses, and its flanks looked like chrome. Panel edges narrower than a pixel gave rows of white dots: they get rough there.
- Glass with `blend_mix` fades its reflection with its alpha: clouds in a rear window got a third of their light. `car_bent_blend` is premultiplied now.
- Leaves like green paper some 20 m away: a card of 1.2 m is 40 pixels wide there, its picture's gaps are averaged away and the whole card shows.
  Twice as many cards of 0.85 m, of unequal size (0.62 to 1.38) and not all from the same twig end (that made balls), look like a crown. All in
  `make_trees.py`, which needs no Blender; pictures in half a minute with `tests/tree_gallery.tscn --time=1 --turn=-82 --at=32,60`. The flat pictures
  for far away need 9 minutes on the software renderer, one species less (`build_trees --only=spruce`).
- Against the sun even a thin volumetric fog (0.00012 a metre) laid a brown veil over everything beyond 60 m: hill 90 of 255 with it, 36 without.
  By day it is 0.00005 now. Measure with the option off before touching the shades.
- Soft shadows with the true width of the sun (0.5 degrees) are all grain at 16 samples. 0.26 and the next quality up look the same without it.
- `timeout ... xvfb-run godot` in the cloud stops the wrapper, not the game: the next run starts beside it, both take 12 GB and one gets killed. Look for
  the old process first.
- FPS of all this is NOT measured (no tests on the PC). Costly parts and their rows: soft shadow edges "Ombre" from "Alte" on, the car's mirror "Case e alberi
  riflessi sull'auto".
- look_around_test failed once in the full set ("driving: it waits a little") and not for its author: it turned the view before the car drove, and a slower start from 3 to 5 m/s, with other tests beside it, gave the view time to swing back. Turn the view only once the speed is reached. The game was right.
- Build 38 (new light, 30 denser trees) was about 10 fps slower than 37 in central Lugano on the main PC (54 against 63), mostly the Ultra shadows of the denser trees: no cloud test sees that. After a change of the trees measure the shadow pass on the PC before anything else is added.
- After all shaders changed, the first picture of Lugano on the software renderer took more than 250 s (frames of 46 s while it makes the shaders): give it 900 s in the background, it is not a hang of the loader.
- Build 38 on the PC (RTX 4070, 1440p, Ultra, central Lugano): 54 fps against 63 of build 37. By shadow level: Ultra 53, Alte 58, Medie 67, Basse 71.
  Three causes, repaired for build 39:
  - `light_angular_distance`: every pixel first searches what shades it. Now one `shadow_blur` for all (2.2 to 2.6) and the medium filter also in Ultra,
    whose map is finer; side by side the pictures look the same.
  - The new trees went into all four shadow maps whole. Each has a mesh of its own for the shadow now (30 % of the cards, larger), and the visible
    levels cast none.
  - Leaf cards bent in four triangles at all distances: two from 50 m on. An extra level of detail alone had saved nothing: count first
    (`look.tscn` prints triangles seen and in shadows). Same view, morning: 37 5.70 M seen, 3.86 M in shadows; 38 6.52 and 5.09; now 5.71 and 3.80.
- Fine parallel lines on sunlit asphalt with shadows on "Basse": the ground shaded itself, a texel is as wide as a hand there. More bias for that level.

- FPS of all this is NOT measured (no tests on the PC). Costly parts and their rows: soft shadow edges "Ombre" from "Alte" on, the car's mirror "Case e alberi
  riflessi sull'auto".
- look_around_test failed once in the full set ("driving: it waits a little") and not for its author: it turned the view before the car drove, and a slower start from 3 to 5 m/s, with other tests beside it, gave the view time to swing back. Turn the view only once the speed is reached. The game was right.
- Build 38 (new light, 30 denser trees) was about 10 fps slower than 37 in central Lugano on the main PC (54 against 63), mostly the Ultra shadows of the denser trees: no cloud test sees that. After a change of the trees measure the shadow pass on the PC before anything else is added.
- After all shaders changed, the first picture of Lugano on the software renderer took more than 250 s (frames of 46 s while it makes the shaders): give it 900 s in the background, it is not a hang of the loader.

## Far woods tree by tree (1.1.2027)

- The far woods were one surface with a vertex every 12 m: from the jet a lump of green behind a hard border at 1.5 km. The packs have no single trees out there, but the
  surface minus the far ground is the wood's height, and its colour says conifer or not. That is enough to plant single trees without new packs. Counted in 12 tiles:
  0.99 real trees of 5 m and more per place of our pattern in woods under 8 m, 0.65 at 12 m, 0.6 from 20 m on (the younger trees of `_more_trees` come on top).
- A MultiMesh of flat (2D) transforms is 32 bytes a tree, and a shader may read any numbers out of it (`MODEL_MATRIX[0].x` and so on) while its node only moves.
- `sun_to.w` is the sun's strength and goes over 1: as a share it must be cut at 1. Without that the shadows multiplied by less than nothing: pitch black spots.
- A shadow laid flat on the slope hangs in the sky beyond a crest and becomes a streak with a sun along the slope: none where the ground is seen from the side or the sun
  stands under some 10 degrees over it. Stencil (`compare_not_equal`) keeps overlapping shadows from adding up.
- Single trees in gardens, meadows and thin strips: their places ARE in the installed packs, in each tile's `_r4.scn` (I first wrote that new packs were needed
  without looking there: wrong). `MeshFile.chunks` reads them without loading the scene, `FarWood._lone` puts them into the same draw as the wood of the tile:
  +0.03 to 0.15 million triangles, no draws more. About 4 in 5 ms a tile are for reading: inside the far view's job that made a jump 4.0 s long instead of 2.4
  (4 cores), so they are read after, a few tiles at once (`later`, `more`): 2.9 s. `--far_lone=0` to compare.
- Wooded hillsides at 150 m to 1.5 km (michi's target for Melide): lime balls on beige ground. Three causes, none in the tree models: no shadow map reaches there, so
  the ground between the crowns had full sun; the packs have a tree only every 9 m; all trees had the tint of street trees. Now `layer_wood` darkens the woods' layers
  with the distance (terrain.gdshader), `TreeLibrary._fill` puts flat crowns into the empty 6 m squares (seen from 170 to 260 m on, +0.07 million triangles, no draw
  more, `--fill_woods=0`), and trees on woods' layers carry 2 more in their seed (fillers 4), by which `tree_tint` makes them darker and more varied.
- The tint must ease off near by: where the sun's shadow map works too, the same factor made the edge of the wood almost black. And the trees at the wood's edge stand on
  other layers (Bank, ForestRock, verges): with the inside layers only, they stayed lime. Mean colour of the slope in the target 58 65 43, before 90 102 49, now about 59 67 42.
- `render_loop_enabled = false` while the map loads: 460 s instead of 50, the workers wait for the drawing. `disable_3d` is enough.
- Without VK_ICD_FILENAMES on a software Vulkan, `xvfb-run godot` falls back to OpenGL without a word, with other colours and no sky.
- The three shaders of the far woods came in DrawAhead and in the kept list, but not in ShaderWarmup.SHADERS, and shaders_test said nothing: it only asks for the `world_*` ones. Every new shader that a loading thread can need goes into that list.
- tests/kinds.gd after the far woods: the flat tree's quad has tangents (format 0x17), DrawAhead had been told a quad without (0x13). Copy the format that kinds.gd prints, don't guess it.
- The crowns that fill a wood from afar (TreeLibrary._fill) were only in the flat pictures. NearSolids makes these anew from the lists of the near trees when one breaks, so one felled tree took the fillers of 192 x 192 m with it. destruction_test found it ("906 trees near, 1029 far"): whatever is put into the flat pictures must also go to _far_again (meta "fill").
- Woods after the owner's picture of Melide (2.1.2027), what did not work: normals of a ball at 0.55 and the picture read 1.8 times coarser gave balls of plastic; crowns at 0.84 or 0.7 of their size
  showed more ground, not more wood. What did: leaves as sharp as they are, 96 instead of 64 filling places a side, and fillers on rocks, banks and verges INSIDE a wood too. The pale
  ground of the right slope was `ForestFloorVerge`: no wood for `woods_of` (it ends in Verge) and only half shaded by `under_trees`. Count a tile's layers before guessing which one is pale.
- `tests/far_wood_look.tscn --variants="a:WOOD_SOFT=2.5;b:..."` draws the same view with other constants in the shaders, without loading again: setting `code` of a loaded ShaderInclude or Shader is enough.
- `git config core.autocrlf` on Windows gave CRLF, and every scripted replacement over several lines found nothing. Set it to false in the clone before the first checkout.
- Packs on a hard disk with other threads: opening all 94 took 144 s, a folder with hard links to the 8 that a view needs 3 s.
- A typed `Array[MultiMeshInstance3D]` refuses nodes that were freed meanwhile: 240 `ERROR:` lines while far_test said "all passed". A list that may hold freed nodes stays untyped, and after every test count `^ERROR:` and `SCRIPT ERROR` in the log.
- `MeshFile.raw` leaves the key `aabb` out. A mesh built from changed arrays needs its box computed from the points, otherwise the tile is never drawn, without a message.
- Single trees over pale speckles high up: beyond the real terrain (3.8 km) the far ground kept its meadow and rock colours under the wood. FarWood.ground_mesh darkens its points where the wood's surface stands over them; meadows have no such surface and stay as they are.
- A switch that is read while the world's index is built (`FarWood.singles`) cannot be turned at run time to measure its cost: tiles without files were asked for, and the long frames of that run were the errors'. Measure it with the option at the start.
- Build 42 had blue-green trees beside the road to Pura: the cold tint made for the slope of Melide (blue x 3.7) held for a wood's trees at every distance, and only Melide had been looked at
  from the PC and the cloud. `tree_tint` now has a tint of its own near by and goes over to the far one from 120 to 480 m. After each change of it look at a road in a wood too (Terrani: tile 18,12).
- The same slope is darker on the card than in the cloud (28 40 30 against 46 58 45 of 255): the cloud pictures have no indirect light. Compare numbers only with pictures of the same kind.
- A mountain in the air west of Pura: the far ground ends at the map's border, which has a bay (cells x < -4, y < 6), and behind it stood the cut side of the land beyond. Not a fault of
  loading. `world/far_border.res` (tools/build_far_border.gd) goes on from the edge's heights and sinks into the plain within 6 km: one mesh, one draw, 58,000 triangles.
- The painted shadows of the far woods cost more than their triangles say: 0.9 ms of the card with all of them, in a closed wood nobody sees them beyond 2 km. Trees outside the woods keep theirs to 3.3 km.
- `alpha_to_coverage` with ALPHA_ANTIALIASING_EDGE on the far woods' trees cost 0.6 of their 2.0 ms in flight (they are drawn a second time), and pictures and a gliding camera show no difference. On the nearer flat trees (tree_far) the ridge against the sky gets jagged without it: it stays there.

### Crashes and breaking: the sounds (2.1.2027)
- Licence before push: 80 of the 94 recordings come from the Sonniss bundles, allowed inside a finished game, not as single files, and this repository is public. They were pushed to a
  branch before anybody asked that. Now they stay out of git: `tools/put_blows.sh` lays them into `audio/blows/` (ignored) before a build; that branch is never merged, only its code.
- michi on the first ones: "tipo delle merde". Why, measured with `tests/blow_test.tscn`: each was one cut of 0.5 to 0.9 s (a car door, a bin, an axe), so head-on at 60 km/h
  was a click of 0.2 s and a house wall that came down had no sound of its own. Now a blow is up to five recordings laid over each other, and what breaks goes on for 2 to 4 s.
- A car that lies against a guard rail is "hit" in every physics step. The old wait of 0.16 s made a machine gun of it. `BlowSound._felt` keeps the last blow, fading: only a harder one is new.
- What breaks must not be a child of the car: one drives on, and the wall fell beside one's ear. `top_level` players that follow `WorldOrigin.shifted`.
- Forty things that break in one step (an explosion) all want the same kind of sound at the same time: each kind has 3 voices and 0.07 s between two, and they are spread over 0.9 s.
- Old film libraries (USC, CC0) have real car crashes but no treble above 5 kHz, hiss, and often an engine or a skid in front. Under a modern recording they give body, alone they sound like a television.
- A recording of a collapse does not die away like a blow (the next wall follows). `"dies"` in make_blows.py fades it. Cuts were checked as spectrograms: second blows, hum and late starts show there at once.
- To test sounds without importing all textures: copy the project without pictures, models and `.import` files and import that, 9 s instead of an hour on a small machine; blow_test and sound_test run there.
- A new workflow of a thread needs its own branch in `branches:`; the first push of the branch with [skip ci], then a push that changes only the list starts it.
- `world.ground_name` failed on a body that had just been taken out of the tree (a guard rail that parted: no parent). Blows ask for the ground of what they hit, so ask for the parent first.
- `destruction_test` runs with `--headless` (a minute, no Vulkan needed). `--what=rail` finds nothing from most places: rails are far from the villages and the ground there is not solid
  yet. From `--spawn=manno` the next ones are 490 m away; jump the car there first (`jump_to` with tile and p of the rail), then look for free ground.

## The radio (`godot/game/audio/radio/`)

- Songs are read by `voices.gd` on a thread of its own, not by `ResourceLoader`. Their `.import` says `importer="keep"`: only then does the export put the raw file in the pack, and
  only through `include_filter`. New folders of songs need a line there.
- No free recording from Ticino itself was found (Commons, archive.org, incompetech, Jamendo copies, 2027-01-02): no bandella, no choir. Free Music Archive wants a login, freepd.com is closed.
- On archive.org a commercial record put up as "CC0" by somebody else is not free. Records count only when published before 1927 and the composer died before 1957 or is unknown.
- The sources differ by 27 dB in loudness: one peak of a click fooled a peak level, so everything is set by LUFS (`make_music.py`). Nobody had listened to the cleaned records by then.
- `menu_test` with the made-up zone runs headless in a minute; only its search for "Magliaso" fails there. The old packages in the project files (30.12.2026) no longer build.

## The garage: new vehicles without a shared list (2.1.2027)

- Sizes of the compact car stood as numbers in nine files (rays of the wheels, crush, guard rails, breaking, traffic, grass, camera, dials). They are in `CarSpec` now, and
  `Car.half` is what collides. A new place that needs the car's size asks those, never a number. tests/garage_test drives a car of 0.49 m wheels to find what is left.
- GDScript: `breaking.gd` has no `car` of its own in every function; a replace by script over several files needs the import run at once, which names each such place.
- A person on foot is the game's one body too (`Mover`), and the car left behind is a `Parked`. The other way round (car stays the body, person a second one) would have
  asked map, origin, breaking, traffic and sound to follow two things.

## The boats (2.1.2027)

- One function gives the waves (`Lake.wave`), for the physics and, with the same numbers, for the shader. Wave lengths and times go whole times into 384 m and 384 s, as
  the water's small ripples do: else a move of the origin or the clock's new start is a jolt under the hull.
- Steering had the wrong sign twice at once (force at the stern and lean), so the boat leaned outwards and ran straight. Check the circle and the lean by numbers
  (tests/boat_pool) before looking at pictures.
- Planing lift as a plain force shakes at 120 Hz: it needs its damping worked out within the step (implicit), as a tyre's spring does.
- Without gas the sports boat ran on for 215 m: a propeller that is not driven is a brake and has to be in the model.
- Blender merges equal material slots in a boolean cut, and the numbers of the faces' materials then mean others: give the materials once, after the cuts.
- `_set` is a method of every Object: a helper with that name and other arguments is a parse error, and then the whole vehicle is missing from the menu while
  garage_test still says "all passed". Look for SCRIPT ERROR too.
- Particles do not move while `disable_3d` is on, and the wake's compute steps do. A test that saves time so has to draw the last second in a small window.
- The map in the software renderer takes minutes for one picture of the lake. tests/boat_water.gd shows sky, water and boat without the map in 30 s.
- What the player left last is "the car's place" only on land: a boat boarded from foot stored a place in the water, and the car would have come back in the lake (Boat._in_lake).
- `height_at` and the lake's rectangles are missing for a moment after a jump. "No ground known" is not "shallow": tests must ask for both before they call a place a shore.
- boat_test failed once in four at the shore: on the waves the mahogany boat drifts up to 0.7 m in two seconds, and the place had been chosen 0.2 m from the limit. The
  place now has 0.5 m to spare, and one may get out in water up to 1.5 m.
- First picture on the real lake (build 40): the spray came in separate puffs, because its start jumped from wave to wave with the hull's first wet place. That
  place and the amount are smoothed now. Near the boat the water was blurred: the lake's ripples are made for the shore's distance, the net has two finer ones.
- First speed run of the boats on the real card: at "full gas" they lay on the shore (0 km/h), and "flat lake" had its waves, because the game showed them again after the
  test hid them. A measure prints what it measured (speed, lowest speed), and a switch belongs into the thing itself (LakeWaves.off).
- On the real card the water round the boat was grainy, and the waves cost 2.1 ms (1440p, Ultra). Grain: ripples as fine as a pixel, and a random start of the mirror's
  search. Ripples are read a little blurred now and the start is nearly fixed. Cost: the wake read 169 cells for each cell, now a group of 8 x 8 reads its 400 once.
- Zones in two parts (`.part1.pck`): with only one of them the middle of Lake Lugano was dry for the search of the moorings.

- far_test said "1 twice" in 3 of about 14 runs. First explanation, wrong: "`load_now` can end in a picture with a cell still double by design"; waiting 120 more
  pictures in the test did not help. Real cause: a real tile that waits for its far cell (`FarView._held`) was never let go when the player had moved on and that
  cell was no longer wanted, so it stayed over the far ground for ever. `_apply` now drops such entries.
  After 9 good runs it came back once in 8, second cause: a real tile whose files were still being read when the player moved on was added though no longer wanted, and nothing
  looked at the tiles again until the next crossing (`TicinoWorld._add_ready`). A fault that shows once in eight runs is not repaired because nine runs pass: print what is double (`--dbg`).
- White dots on houses some 400 to 700 m away while the camera stands still (found by the houses thread, in the cloud and on the card): window frames and other parts that are
  drawn two tiles far go over 324 m of distance, pixel by pixel, and nothing like them takes their place, so most of a street behind was seen in the pattern. They now go in
  clumps of 12 m like the things that are drawn farther (`world.gdshaderinc`, `fade_far` from 700 m on). Found by reading the code; the picture before and after is still to be taken.
- people_test passed in its own container and failed after the merges, 3 of 3. Nothing was broken: the car had come to rest with a tree in front, and people step
  0.8 m aside from a tree (out of reach of the talk); the step to climb was laid along the world's axes, not away from the car; and walkers were counted only
  if present at one moment, by net distance. A test that puts things down should first go to free ground (`nearest_road()`) and measure from there.
- jet_test's gun part needs `--traffic=1`; without traffic it is left out.

## Exhaust bangs and tyre marks (2027-01-02)

- An additive, unshaded box that is marched through (`exhaust_fire.gdshader`) showed as a pale box at night: the scene's fog is added to every pixel of it.
  Such a shader needs `fog_disabled`.
- Fire that is only added (`blend_add`) to a sunlit road turns to cream: the grey of the road comes on top of the orange (seen on the main PC, 2027-01-02).
  `blend_premul_alpha` with the fire's thickness in ALPHA covers part of what is behind it.
- The same fire is orange by day and a white spot at night, when the exposure is wide open: `Exhaust` takes `daylight.night` into account.
- `engine.throttle` is no measure of the driver's foot, the traction control and the shifts cut it: the bangs of a lift look at `car.gas`.
- A tyre mark must not end when the wheel grips for a moment: the ABS cut one braking into dozens of pieces (one node each). `SkidMarks.GAP`.
- The sources of the recordings in the draft `godot-recordings`: its `sources.json` only has the last fetch. The licences of the exhaust recordings are in
  `git show 4eda261a:godot/game/audio/source/sources.json`. The loud hits in "Renault Clio IV RS Trophy" are the drums of its music, not pops.

## Map, search, minimap (`godot/game/ui/map/`, `godot/export/map/`)

- The traffic's net leaves out quiet streets (`QUIET`), so a house there had no road: the map has a file of its own with every road of `ai/roads.json`.
- OpenStreetMap names 57 % of the roads' length; the official addresses beside a road name some of the others (63 %).
- The official list has 63,000 entries without a number (sheds, garages): left out, except where a street has no number at all.
- 85 % of the addresses are within 72 m of a road of the level; the rest are mostly huts on the alps, and the signpost says how far the road ends.
- `LineEdit` takes Esc for itself (it only stops writing): the map reads Esc in `_input`. It also gets the repeats of the key that opened the map.
- `set_anchors_preset(FULL_RECT)` on a control that is already in the tree keeps its size, here zero, and nothing is drawn: `set_anchors_and_offsets_preset`.
- `--import` of a fresh clone takes some four minutes; stopped halfway, every test fails at pictures that are missing. Run it in the background.
- Pictures of a page need no world: `tests/map_look.tscn` takes 4 s with `gl_compatibility`, the whole game minutes.
- An overview alone must not stand in for the close scales: 40 m a pixel blown up fifteen times looked broken. `MapTiles.sharp(m)` says when the
  printed map is good enough; otherwise the roads are drawn. Look at the pictures with AND without `ticino.tmap`.
- swissNAMES3D gives a place once per language at the same point (Lugano and Ligiaun). The search keeps them all, a label takes the post's name.
- Minimap as a relief model (2.1.2027): `draw_mesh` with a transform far from the origin drew nothing, without any error: Godot takes the mesh's own
  box for the item's place and leaves it out as off the screen. `RenderingServer.canvas_item_set_custom_rect(item, true, <large rect>)`.
- A canvas shader knows `TEXTURE` only in `fragment()` itself, not in a function: a `#define` does it.
- Planes one under the other in one picture bleed into each other at the edge (dotted lines between tiles): clamp to half a texel of the plane.
- Flat drawings have no multisampling: the houses have a rim of one pixel that fades out (`mini_roofs.gdshader`), the roads count their distance.
- Outlines rounded to the file's 0.25 m can cross themselves, then `triangulate_polygon` gives nothing: `roofs.py` repairs them after rounding.
- The spawns `_spawn_pura` and `_spawn_magliaso` count only in ti_0_0. To start a test in another zone: `--spawn=<column>,<row>,<x>,<y>,<z>,<degrees>`;
  `--packages=` wants the folder, not the `.pck`. A wrong one waits for ever without a word.

- The level's starting places are no place names: "race_101_monte_bre", "mid", and a `ti_1_0_spawn_magliaso` that stands in Lugano. Maps and the search
  take swisstopo's names, and of the starting places only the `spot_` ones, with Italian names in `MapPlaces.SPOTS`.
- R and the signpost put the car into the right lane, a quarter of the road's width from its middle. On a road of 5.4 m in Paradiso a wall stands 1.5 m
  from there: the car started in contact with it and was pushed 0.7 m aside, now and then with two wheels in the air. `Game._room_near` now asks
  `Car.fits` and takes the nearest free spot on the same road (its middle, or up to 9 m along). "On asphalt, upright" did not find it: a test that puts
  a car down must also ask whether anything touches it (`tests/map_play.tscn --part=rescue`, 45 spots in Magliaso, Airolo and Paradiso).
- In the finest scales of `ticino.tmap` the south is white beyond the border: the 1:25 000 map ends there, it is no missing sheet.

## The people on the street and the player on foot (2027-01-02)

- Cloth under cloth came through as soon as a figure bent: what lies under another piece for good is cut out at the export (`covered` in `godot/people/export.py`),
  with two rings of triangles left along the edges. Two thin shells so near each other cannot be kept apart by weights.
- Bone weights by the distance to the bones alone gave the sides of stout figures to the arms: walking pulled the jacket off the shirt. `wear._arms` has a line between sleeve and side.
- A shell thinner than the marching cubes' cell (5 mm) tears. Jackets reach a little into the body now; that inside is then cut out.
- Blender's joints came into Godot with Blender's axes (z up) under turned hips: a pose in the game's axes is `BLENDER_BACK * q * BLENDER` (`Person._turn`).
- Arms by angles never found hips or chin. Gestures name where the wrist is and where the elbow points, two bones are solved (`Person._reach`).
- `TrafficNet.limit` counts thirds of m/s (50 km/h is 42): taken for m/s, no road was slow enough and nobody appeared, without an error.
- `Parked.door()` looks for a free side: the player's own body, which stands there, is no wall for it.
- A test that switches `RenderingServer.render_loop_enabled` off hangs here: the warm-up of the shaders and the loading screen wait for `frame_post_draw`.
- Build 40 on the PC: 12 people cost 3.5 fps in central Lugano and brought pictures of 27 ms (slowest 1 %: 37 fps, without them 49). Found and changed:
  - `SSS_STRENGTH` on the skin, the only one in the game: as soon as one such material is in sight, Godot draws the whole picture with other programs (separate highlights) and
    adds a pass. Never use it for something small. Not measured alone.
  - A place was looked for in one picture (some 30 rays and shape tests, every lane around): now `await _breath()` stops after 0.11 ms and goes on in the next.
  - Figures were built when they came and thrown away when they went: now `_stock` keeps one of each, made and drawn once behind the loading screen.
  - All thought and moved in every picture: now by distance and view at 30, 16 or 5 a second, and glide between. No shadow beyond 38 m, no fingers and toes beyond 22 m.
  - `tests/people_cost` (headless, 12 people, somebody replaced every 2 s): mean 0.37 to 0.24 ms, slowest 1 % 1.38 to 0.60, slowest 2.1 to 0.8 ms. Two such tests at the same time
    on four cores measure each other: slowest 1 % was 7 ms.
- Heads of people 20 m and more away glowed like lamps in build 40, different ones each time. With MSAA a pixel at the edge of a triangle can read the vertex colour beyond the triangle's
  corners; on triangles smaller than a pixel far beyond, and the power of 2.4 from sRGB makes thousands of it, or NaN below 0. Seen in the cloud with MSAA 4x, `glow` and the figures at 25 m, not
  at 5 m and not at 22 m with TAA beside it. Every shader that reads `COLOR` through a power clamps it first. Neither the light under the skin nor `gaze.z` had to do with it.
- People stood on the roadway beside the kerb: a place was any asphalt 2.5 to 5.6 m from the lane's middle. The pavement has no name of its own in the collision (`ASPHALT` as the road, or `CONCRETE`), so
  `People._kerb` feels its way outwards from the lane for the kerb: a strip of `CONCRETE` or a step of 5 cm in 25. `_on_pavement` then asks that the place lies higher than the road before the
  kerb, for who walks too. No kerb, no people.
- The software renderer needs minutes for one picture of the whole game at full quality. For figures alone a tiny project with links to `people/` and the shader gives one in ten seconds.

## Sunset and daylight after all the owner's target pictures (2027-01-02)

- Houses in the valley glowed at sunset: the sun was behind a mountain 2 to 4 km away that cast no shadow, and the exposure had opened already.
  With a low sun the shadow cascades reach 4 km (`Daylight.RANGE`, `LOW_SUN`), the far ground casts too, and the exposure opens after the sun is down.
- The milky veil over sunlit walls was glow: its threshold of 1.6 lay below a white wall in the sun. By day it is 6, only the sun and its glints glow.
- Cone-shaped clouds came from a height profile that narrowed from the base up; a dome (`tall`, smoothstep over the depth) makes them round.
- "Dark corners" and grain in the owner's pictures were the film look "Forti" (corners 0.42). Now 0 / 0 and 0.12 / 0.02.
- Measure the same fields in the target and in our picture and compare numbers. A single picture misleads: what fitted in Magliaso was a third of a stop
  too bright in Melide, where more walls face the sun.
- Walls: pale plaster (albedo near 0.8) burnt out with any exposure that kept the road right. `world.gdshaderinc` holds it at about 0.6. Take the factor from
  the colour BEFORE the stains: after them it flattened the stains too.
- The indirect light was merged but never on at the start: `game.gd` applies a fixed list of options there, and a new one has to be added to it.
  `light_field.done()` said yes right after switching on, because it still looked at the old place.
- All pictures white on Windows, no fault on Linux: git wrote CRLF, and Godot's shader preprocessor then loses the second line of a macro that ends with a
  backslash. `godot/.gitattributes` keeps LF.
- `tests/look.tscn` hung for ever at "jobs 24": the jump was drawn by the software renderer, and the workers wait for a drawn frame (5 s) for every step. The 3D view is now
  off before the jump as well: 70 s instead of never. In the cloud add `indirect=0`: the light grid needs more than 10 minutes there.
- Streets in the shade were nearly black and blue (13 22 34 of 255 against 48 51 60 in the target): FILL 0.16 to 0.26, and the morning is exposed 12 % more.
- Lugano at 19:00 ran at 44 fps against 59 at noon: all of it in the shadow pass (7.8 against 2.2 ms), nothing in lamps, fog or beams. With a low sun Ultra now uses a map of 4096
  instead of 8192 (3.0 ms). Measure passes with `--gpu-profile` and switch one thing off at a time: the lamps had been the first guess.
- Build 40 had the sunlit parts right and the shade nearly black (bus station at noon 29 36 46, wished 48 51 60): the repaired indirect light had taken away what the fault had given.
  The shade follows `FILL` (0.42 now), not the exposure, which would lift the sunlit walls too. Judge shade and sun as two separate fields.
- FSR 2 at 67 %: cars that move have stepped edges and unreadable plates, still things are smooth. The traffic's shader moves its cars, perhaps without motion vectors (not checked).
- TAA (`aa=6`) is killed for lack of memory in the cloud; test it on a graphics card only.
- On the card (Direct3D 12): TAA, TAA + MSAA 2x and FSR 2 run without errors. TAA smooths leaves but loses thin far road lines, FSR 2 at 67 % is restless in woods, MSAA 4x
  is the calmest when nothing moves: it stays the default. The first switch to TAA while driving stops the picture for some seconds (new pipelines).
- Sunlit road and walls were a sixth too bright while sky and shade were right. The cause was not the sun but the indirect light, mixed in several times over (repair 5a56dcb7).
  A weaker sun (20 %) against it had to be taken back to 6 %. First switch off what was added last, and measure again, before turning at the sun.

## Guard rails and railings (2027-01-02)

The owner's pictures (1.1.2027): railings in the lane at the Magliasina, two rows side by side, guard rails that look poor.

- **Where the faults come from.** The map's own guard rails are nearly clean after `rails_fix.py` (no crossing, a few metres near a lane in two zones). The faults
  were railings baked into the meshes of hand-made places: `magliasina_caslano` has a box-beam rail over the bridge that already has the railing of `ponte_magliaso`,
  `colomba` a pipe railing in the first hairpin's lane. Measure first which kind is at fault.
- **Who repairs them.** The hand-made places stay as they are in the map (agreed with MagliasinaNG), so `godot/export/railings.py` works on the exported package, after
  `shopwins.py`. It cuts the old ones from the meshes *and* from the collision cells and lays instances. `--count` only counts.
- **The models** are made in Blender by `godot/rails/make_rails.py` and made into meshes by `game/tools/build_rails.gd`. The game puts them in the place of the packages' simple
  ones when a tile is loaded (`world/road_rails.gd`), so packages that are already installed get them too; `--rails=old` shows the old ones.

  | Step | Command |
  |---|---|
  | 1 | `python godot/rails/make_rails.py <folder>` (pip install bpy); copy `railing_*_1.json` to `godot/rails/pack/` when they changed |
  | 2 | `godot --headless --path godot/game -s res://tools/build_rails.gd -- --from=<folder>` |
  | look | `tests/rails_look.tscn` (models alone, seconds), `tests/far_wood_look.tscn` (places of the map, same views before and after) |

- Names: `italy_guardrails_basic`, `_end_cw`, `_end_ccw`, `railing_bars`, `railing_pipes` in a package; `guardrail*`, `railing_*` in the game. `near_solids.gd` tells by the
  name what gives when hit; a railing gives at a third of a guard rail's force (`give`).

Mistakes on the way:
- The coarser levels of a chunk must follow it at once among the tile's children: `NearSolids._things` ties a level to the chunk before it. `add_sibling`, not `add_child`.
- The first meshes had no tangents. Then the vertex format is not one of `DrawAhead.WORLD` and the first guard rail in view would make its shader anew: a long picture.
- Metallic zinc (0.55) was nearly black on its back and blue in the sky's reflection. Weathered zinc is a pale grey paint to the eye: metallic 0.28.
- A box rail whose pieces jump up and down by 1.2 m (`magliasina_caslano`) was found only in bits while a run had to go on at the same height.
- The spacers high on the posts counted as posts, so the feet seemed 0.7 m too high. A pipe with bends is one connected part: `straight()` cuts it at its bends.
- Asphalt under a pavement or beyond a bridge's railing is no lane: what lies highest at the place counts, also the place's own stone. Without that the bridge's good railing was moved.
- Platforms: without the place's own floor in the heights a station's railing "hung" 1 m over the road and would have come down to it.
- The count was 0 and the railing of `colomba` still was wrong: the posts of a place are sunk by up to 0.7 m, the pavement lay higher over their feet than `judge` looked (0.4 m), and the
  moved railing was buried with one slanting bar showing. Now it looks 0.8 m up and lifts too (`UP_M`). Look at the pictures, a count in plan does not see heights.
- On a slope the new beams showed what the plain ones hid: the packages lay each piece by its own ground, one joint in ten is off by more than 8 cm, the worst by half a metre, like stairs.
  `RoadRails.join` lets every piece go from joint to joint when a tile is loaded (`tests/rails_join_test.tscn`).
- `destruction_test --what=rail` looked for the packages' mesh name and found "0 of rail"; it knows the new names, and `--what=railing_bars_0` works too.
- A picture test with the whole game drew for 10 minutes and made no picture (the loading screen switches the 3D view on again). For places of the map take
  `tests/far_wood_look.tscn` (no car, no menu): one minute for a place in the cloud.
- A second `build_pack.py` into the same folder left materials out of the pack: clear `game/zones` and `game/common` first when only one zone is made for a trial.

## Grass across the asphalt (2027-01-02)
- Strips of tall grass, half a metre to two wide, lay across roads in straight lines (michi's picture near Andermatt). They lie at the borders of the 64 m cells: the
  collision keeps a triangle in the cell of its MIDDLE, and the grass mask of a cell was made from that cell's file alone. Long road triangles reach up to 15 m into the next
  cell. Whatever reads a `col/` cell to know what covers the ground there must also read the triangles of the eight cells round it that reach in (`GrassField.over_edge`).
- grass_test could not see it: it asked the mask only about triangles whose middle lies in the cell.

## A zone packed twice in one checkout (2027-01-02)

- build_pack.gd keeps what it made in `godot/game/zones/<zone>` and makes only what changed. A second trial of ti_1_m1 with other houses, packed over the
  first one's folder, gave a pack without some materials ("Cannot open file ... materials/scissor_many_2s_....res", "could not load objects_31_3_3"):
  Melide was drawn with ground and trees and not one house, and the run still ended well. With the folder moved away the same package gave a whole pack
  (2,846 files made). Why the material files were missing was not looked into. For a trial: move `godot/game/zones/<zone>` away first, and search the log
  of the picture for "Cannot open file" before you trust it.

## Motorbikes (`godot/game/bike/`, `godot/bikes/`, 2027-01-02)

- Nothing holds the bike up but the front tyre and a small torque of the rider. Two hidden side wheels or a fixed upright torque would have been
  quicker, and no fall, slide or wheelie would have come out of them by itself.
- The best test is somebody who presses everything at random (`bike_test --only=random`). It found what no planned test did. `--history=1` prints
  the last two seconds before each fall: read those before changing a number. What it found, in this order:
  - the wanted lean followed a bike that was already falling over (27 falls in 100 s): it is held to what the tyre allows;
  - brakes and gas took grip that the lean needed: they get what is left beside the side force (`_spare`);
  - strong bikes fell 5 to 9 times where the 350 fell twice. Not the power itself: under the brakes the rear hung a few centimetres in the air
    for half a second, swung round, and threw the rider off when it landed. The front brake now answers to what the front wheel carries, not to
    the weight of the bike;
  - a shift down in a bend, and the flywheel after a shift up, broke the rear loose with the gas closed: limiting the gas is not enough, the
    clutch gives way too (`CarEngine.holds_on`, `holds_back`);
  - a rear that swings is caught by the rider's help (`CATCHES`), not when the help is off.
- A stop of hard rubber without damping threw the light bikes 1.5 m into the air from a ramp, and they came down on the rider: it gives back 40 %.
- An engine with nothing below 7000 rpm (the 125 two-stroke) needs a clutch that slips at the revs of its power: `launch_rpm`.
  First I had it only in the branch of the clutch pedal, and the sprint did not change by a hundredth: the automatic has a branch of its own.
- The pictures on the PC found what the random keys had missed: four strong bikes fell in every wheelie with the bars turned. On one wheel the
  bike turned at half the rate its lean asks for, so it leaned more and more. Now the hips turn it harder and the front comes down before it
  leans too far; `bike_test --only=liftbend` holds on to that.
- A scene that drives `BikeRide` with `testing` on must reset gas, brake, steering and `mover.tilt` itself, before the one awaited `jump_to`; the game shows the Hud again in
  every picture, so hiding it once is not enough.
- The pose for upright bars lies flat behind the bike when the bars are low: `bike_rider.gd` moves the hips less the lower the bars are (`low`).
- `import bpy` must stand before `bmesh` and `mathutils`.
- The test "and a car from the menu" wanted all four wheels on the ground where the bike had fallen, beside a slope: three will do.

## Rain and thunderstorms (2027-01-02)

- Patterns of drops, rings and streaks live in world coordinates and the origin moves by 384 m: every period must divide 384, or all drops jump.
- `ivec2 & int` does not compile in a Godot shader: `& ivec2(63)`.
- Looped rain normalised by its mean loudness clipped (peaks up to 3 times full scale, single drops on the microphone): `make_sounds.py` has a "soft" limiter.
- A closed sky with fog made the far trees yellow-brown: `fog_sun_scatter` must be 0 in rain, there is no sun to scatter.
- A flash as strong at night as by day burns the picture out, the exposure is wide open then: a quarter of it is enough.
- The flash uses the sun's own light. One more light would be another program for every material, and a long picture at the first lightning.
- Rain eased in over some seconds at first. The player chooses it in the menu and wants to see it: it is there at once now.
- Flashes: at most three lights in a second, and the row "Lampi" turns them down or off (photosensitive players).
- Wet grip 0.72 of the dry: 100 to 0 km/h takes 1.34 to 1.38 times the dry way (`flat_test`). Under a roof or in a tunnel the road is dry.
- A picture of the real map costs about 5 minutes in the cloud: look at drops with `tests/rain.tscn`, at a whole storm with `tests/storm_test.tscn`.
- A test scene with a parse error does not end, it waits for the timeout: look at the first lines of its log at once.
- `graphics_test` needs the folder /tmp/shots, else only its picture fails.
- First pictures on the real card (Lugano, Ultra, 1440p; a storm costs about 0.2 ms more than a fair day, 4 samples only). Repaired after them, NOT yet seen
  on the PC again: the rear window seen from behind was grey noise (drops under two pixels now fade), rings by a street lamp at night looked like blisters
  (thinner, flatter), TAA swallowed the streaks (`strong` 2.5 in `rain_drops.gdshader`), the mirrors showed a dry green road, a storm by day was too dark.
- Second look on the card (79070ba7): window, rings and TAA streaks right. Mirrors still green, wiped glass still full of drops, cabin nearly black. Then:
  mirrors lose their colour in rain, longer wipers, drops start small after a sweep; not seen on the PC again. The cabin is black plastic: of 255 it has 38
  on a fair day, 28 under clouds, 21 in a storm in the test scene, so it was left.
- Fps, Lugano centre, car still, Ultra, 1440p, PROVISIONAL (another heavy job ran on the PC): fair day 53.8 mean, 37.8 slowest 1 %, storm 52.2 and 22.0; card
  18.21 and 18.26 ms. The picture in which a flash is born took 18.7 ms; a 52 ms one came near a flash, but the fair day had one too. Measure again.
- Open: no picture under a real bridge; the picture test of the rain sometimes does not end after its last picture in the cloud, cause unknown.

## Indirect light by the place (2027-01-02)

`world/light_field.gd`: a grid of 3 m cells round the player, made by compute shaders, tells every surface how much sky it sees and what
sunlit ground and walls throw back.

- `IRRADIANCE` and `RADIANCE` are mixed by the engine as `mix(its light, rgb, alpha)`. The shader gave rgb already multiplied by alpha: shade
  came out brighter than with the option off (road in the shade 62 instead of 42), and the exposure was lowered to answer it. Check a new light
  first at a level spot in the open: it has to look the same with the option on and off.
- One wrong light is easily hidden by tuning another one. Two threads that work on light have to measure the same spots, off and on, and tell
  each other the commit.
- `#include` inside an included `.glsl` file is not followed: include all files in the outermost one.
- A macro over several lines breaks in a clone with Windows line ends: pictures all white. Each macro on one line, and `godot/.gitattributes`.
- `texture_get_data` gives nothing without `TEXTURE_USAGE_CAN_COPY_FROM_BIT`.
- The grid is a ring of tiles, so a slot holds the data of the tile that was there before. `light_there` has a bit for each tile that is ready.
- Cells inside houses see no sky and darkened the walls outside. Each cell has a weight, near 0 in the dark inside, and values are stored
  multiplied by it, so the card's own filter leaves them out.
- Laying a tile's walls in pieces over several frames did not shorten the longest step on the card (1.6 ms): the largest triangle decides it.
- Without a graphics card `look.tscn` waited more than 10 minutes for the light, because each step waited for a drawn frame of the map. It now
  switches the 3D view off meanwhile: 57 s. An unknown name in `--list` (`graphics=indirect:0`) is taken silently: the option is `indirect=0`.
- After a change in a shader the software renderer needs 5 to 8 minutes for the first picture, then it has the shaders in its cache. Two places in one run
  need more than 15 GB.
- Ray tracing does not exist under Direct3D 12 in Godot 4.8: `rendering_device_driver_d3d12.cpp` of 4.8-stable answers every ray tracing call with
  "not currently supported by the D3D12 driver" and `has_feature(SUPPORTS_RAY_QUERY)` is false there. `--rays=1` cannot change that.
- A start that waits in the queue of `gioco.py` reads the working tree when it begins, not when it was asked for: changes made meanwhile are in it.
- Away from the sunlit ground the Environment's light is too grey for a shade: by day about 70 % of it is one colour that stands for lit ground. With
  only less of it the road in the shade was 46 48 50 where 48 52 58 was right.

## Rays of our own (2027-01-02)

Menu row `rays` (off at first): `world/ray_tracing.gd` says what is near, `ray_builder.gd` has the card build search trees, `ray_light.gd` traces. All compute shaders.

- Godot 4.8 refuses every ray tracing call with Direct3D 12 (its driver says "not supported"), and Vulkan is not run on the main PC. So the trees are built and searched in
  GLSL; `tests/rays_test.tscn` compares them with a search through all triangles (must say WRONG: 0).
- Our compositor effect before the opaque pass runs BEFORE the engine makes SSAO and SSIL, so their pictures can't be replaced. Our surfaces read ours from a global shader
  parameter instead, with the distance in alpha: what is not the surface it was traced for (glass, other viewports) doesn't take it.
- `RenderingServer.texture_get_rd_texture` between `compute_list_begin` and `_end` makes the engine do waiting work: "Updating buffers is forbidden during creation of a
  compute list". Ask for all pictures before the list begins.
- Full means full: forgetting everything and beginning again when no room was left never ended (0 meshes after two minutes). Now what is nearest stays, and it begins
  anew only when the camera is 90 m further.
- A mesh of a pack can have the meta "parts" and no table in its material: the game had given it its own (`PotPlants`).
- By day the Environment's one colour stands for sunlit ground and walls. Rays find those themselves, so it is left out, or all shade is brown.
- The centre of Lugano within 260 m: 420 meshes, 1.6 million triangles, 200 pictures.
- In the cloud the shader warm-up takes 6 GB of memory, and the picture with rays was killed for it: `--warm=0` compiles without drawing (tests only). A look at Lugano there:
  `--textures=0 --warm=0 --loaders=4`, a folder with the one zone, no `far.pck`.
- The import of a `.glsl` does not see that a file it includes has changed: after a new field in `rt_frame.glslinc` three of four steps read the old layout and the light
  was silently missing. Change the number in the comment before the `#include` in every file that includes it (a comment behind it on the same line breaks the
  include). `tests/rays_test.tscn` asks every file whether it compiled: the import says nothing.
- First run on the card (2.1.2027): the rays took 28.6 ms a picture at the Pensilina, estimated were 5 to 15. A ray visited 350 nodes, 25 meshes each: the boxes of whole
  tiles' meshes overlap, and with these even the best tree needs 250. Each large mesh now goes into the tree of things as 16 pieces (225 nodes). The card says only
  how long it takes: count the nodes (`probe` in a list of look.tscn) before guessing a time. `raydump=` writes the triangles, to try other trees outside the game.
- `debug=rt` in a list of look.tscn stays on: write `debug=0` in the next item.

## Build 40 was 5 to 8 % slower than 39 everywhere, with 1 GB more on the card (2027-01-02)

- The scripts cost the same: `tests/frame_cost.gd` in a worktree of 39 and in 40, same packs, same drive, twice each (1.58 to 1.81 ms against 1.61 to 1.78 a picture).
- One material with `SSS_STRENGTH` (the people's skin) makes the engine draw the whole picture with other programs, with more buffers and one pass more, as soon as it is in sight.
  The same kind of switch: `hint_depth_texture`, `hint_screen_texture`. Search every merge for them: `git grep -nE "SSS_|hint_(depth|screen|normal)" -- '*.gdshader*'`.
- The exhaust's fire and smoke read the depth and were "drawn" with 0 instances all the time. They are hidden now while there is nothing. What each of the two is worth on the card is not measured.
- Pictures for 3D that were imported without compression and mipmaps (the boats' wood: 24 MB instead of 8): look at `compress/mode` in new `.import` files.
- `tests/card_memory.tscn` (headless) lists pictures and meshes by size. Central Lugano with five packs: 1.8 GB, 490 of it the meshes of ti_1_0, and nothing of build 40 above 20 MB.
  The card shows 9 GB and more, so most of it is buffers of the engine (the picture with MSAA, shadow maps, effects): look there first.
- `destruction_test --what=house --again=1` failed after the merge of b7a9d790: a broken wall "solid again" after coming back. Nothing was wrong: more is read now than before, and the hole is
  cut again after 1 to 2 s of test time, while the test looked after half a second. Waiting for an
  empty `_urgent` was no better (it is empty for a moment before the tiles have been looked at: sign and wall failed then); the test now waits for the state itself, up to 7.5 s, and prints
  the steps (140 to 160 of 120 a second). First let a failing check wait longer, then suspect the code.
- Houses 400 to 700 m away dissolving in clumps of 12 m (d53892c7, builds 40 to 40c) was worse than the loose dots: on the PC a dense strip a quarter of a house wide. Taken back (1000 again).
  Still open: a house should go as a whole, with one value per house. Only `house_looks` carries the centre of its house (second uv); the other parts need it from the exporter. The second
  kind of dots, on nearer blocks, is the change between two detail levels (`change.x`, `change.y`); a hard change has to be tried while driving.
- `destruction_test --what=rail` has to start at `--spawn=spawn_mezzovico`: near the villages no rail can be reached.

## The free camera (2027-01-02)

- `car/free_camera.gd` moves the game's own camera after everybody else has placed it, so whatever reads `game.camera` goes on working. What lives round the
  player (map, traffic, people) asks `Game.around()` and `Game.pace()`, not the car; a new thing of that kind must do so too, or it stays behind with the car.
- A ride's `takes()` swallows every key that is not its own: a key for all vehicles has to be read before it (P did nothing in the jet at first).
- Back from farther than 800 m the map is cleared and loaded round the car (`load_round_car`); its place and speed are kept.
- In a test with `--fixed-fps` the game's clock outruns the loading, which needs real time: wait for the ground, not for a number of pictures.
- "Sei caduto sotto il terreno" in a tunnel (michi, build 41, tile (31, 3)): the question was "40 m below the lowest ground of the tile", and under a mountain the road lies there (121 m at
  that place, 274 m in the next tile; nine tiles in the five zones looked at, also Vedeggio-Cassarate). `TicinoWorld.fell_out` also asks whether there is nothing to land on. Cars, bikes and walkers had it.
  `tests/tunnel_test.tscn` drives there. A check by height alone is wrong wherever a road has ground above it.
- Lamps in tunnels were the street lamps' (off by day), their glass did not shine, and with a street lamp's range (10 m, one every 20 m) the tube had dark rings. `Surfaces.BURNS` and
  `NightLights.TUNNEL`: by day and night, range 21 m.
- look.tscn with a whole zone did not finish loading in 10 minutes here (4.5 s a picture). One tile's scenes in an empty scene with the same lamps took under a minute and was enough.
- A PackedArray read as `dictionary.key[i]` in a loop over 100,000 entries is copied each time: take it into a typed variable first.

## 8 fps when driving fast in the city (2027-01-02)

michi, build 41: 13 to 17 fps at 170 to 200 km/h in Lugano, 70 standing. Not reproduced on the PC in a fresh run. Three causes were found that can each do it; which one it was is not proven.

- The card was full: 11,990 of 12,282 MB after 40 minutes, 10,200 in a fresh run at the same place. What the engine calls "video memory used" are the blocks of Direct3D 12, not what is in them.
  Pictures 3.5 GB and buffers 1.8 GB leave 6.6 GB that no counter names. `tests/card_memory.tscn` now counts the buffers: 57,555 in central Lugano on Ultra with five zones, 1,150 MB in
  4,089 MB of 64 KB blocks. So "the rest is the picture with MSAA" (above, build 40) was wrong: most of it is small meshes. 18,000 surfaces, three buffers each.
  Loading and unloading leaves nothing behind (objects, resources, nodes counted over several trips); the growth is holes between the tiles.
- `CardLimit` shortens the distances of the detail levels at 84, 88 and 92 % of the card (since 45b 89, 92 and 94 %). From 1.6 (Ultra) to 1.0 is 1.4 GB, to 0.6 with a short view 2.4 GB. The engine does not know how large the card is:
  Windows' registry does (`HardwareInformation.qwMemorySize`). The used number hardly falls after something was let go, so a step must not depend on it falling.
- Changing those distances took 80 ms for ten thousand nodes: `TicinoWorld.shift_detail` does it a few nodes a frame, with both choices valid in between.
- For the exporter, the real repair: `house_looks` and `citta` level 2 are 2,200 meshes of some 600 vertices near Lugano. One mesh a tile and material would save about 1 GB.
- Walls that hold: a motorbike pushing on along a stone wall asked "can I break this?" in every step, 7 to 14 ms each, and the engine then made up to 12 steps a picture, which made the picture longer still.
  Now a budget, a memory of walls that held, and 4 steps at most: below 30 fps the world goes slower instead.
- Wrecks: 24 cars leaning on each other never slept (22 of 24 awake 30 s later at 0.00 m/s), and with rubble falling on them the physics server took 6.3 ms a picture, now 4.0. They are put to sleep after 1 s
  without moving; small rubble no longer touches other small rubble.
- `max_resource_descriptors` of Direct3D 12 is 65,536 by default and was used up ("not enough room in the RESOURCES descriptor heap"): 262,144 now.
- A test that counts loaded meshes right after `ready_to_drive` measures the loading: wait for `levels.settled()` and empty queues.
- The driver was reset on the PC under Direct3D 12 too (build 41b, standing at Magliaso, tile (22, 9)); the game then wrote errors for seven minutes. `CardLost`, a Logger, knows the error by its text, holds the
  thread that got it, shows a message and ends the game. All loops of the compute and picture shaders have a fixed end (looked through 2027-01-02); the first suspect is the full descriptor heap.
- `SlowWatch`: below 25 fps for 2 s while driving the log says by itself where the time goes ("SLOW: ..."), at most every 10 s. Look for it first in a log of michi's. Tests: `tests/slow_watch_test.tscn`.
- A script added to a running test series (class_name not yet in the class cache) broke a test that started at that moment: it printed the same error 778,000 times for ten minutes. Commit, import, then start tests.
- The first step of a picture also holds what a test does after `await physics_frame`: 430 ms of "step game" were the test's own loading of the road net.
- Still open: the first wall broken where the collision cell was not read yet (40 to 390 ms, now "body not ready" in the log of --slow).
- The same 64 KB a buffer hold for a MultiMesh: the new hedges and potted plants made 3,300 more lists in central Lugano, 210 MB for 2 MB of places. Three quarters of all lists belonged to detail levels drawn to 50 m,
  in tiles out to 1.5 km. `ChunkRange` keeps them off the card until the car comes near: 5,600 to 1,340 lists, 265 MB less by this count. On the PC it did NOT show: 42 takes as much
  as 41d (centre 9,045 and 9,040 MB, lap 10,099 and 10,116). So count by 64 KB a buffer only to find what is many, and believe only the number of the PC. New repeated things should go through InstanceChunk.
- What `SlowFrames` called "sound" (450 ms after a jump) was the jump itself: code after an `await` runs before the first script. It has a name of its own now, "after waiting".
- Lumps of a broken wall hung in the air: jammed in the opening, or lying on what was broken later. `Rubble._held_up` asks one piece a step whether anything is under it and lets it fall.
- Credits for files of the game are read with `*` only: a line with `{a,b}` names nothing for `shared/assets/check.py --repo`, and the build and the push stop. Write each path.

## Far levels in one mesh a tile, one value a house (2027-01-02, pack format 2, BUILDER 17)

- 100 tiles round central Lugano, Ultra, `tests/card_memory.tscn`: 41,347 buffers in 2,976 MB before, 28,234 in 2,387 MB after: 589 MB less. Draw calls 20 % fewer, triangles 8 % more (a joined
  mesh is not culled piece by piece). On the 25 innermost tiles alone it was only 163 MB: the fine levels stay there. Measure such a change with the outer tiles in.
- What is left: the fine levels of houses have 5 to 7 surfaces in two levels, because pictures outside the shared arrays need a surface of their own.
- White dots on far houses: the dissolve took its grain from the pixel, wall, roof and window parts each for themselves. Now from the house's place in the plan (`uv2.x`), the same in all its parts.
  Parts without a wall near count as a house of their own only from 30 m on; before that 20,925 "houses" came out of 3,649.
- `ivec4[index]` with a changing index in a shader: "OpVectorExtractDynamic is not supported yet", Godot's shader optimizer gives up on the whole shader. Write the choice out. The line is in the log only
  with a renderer (xvfb-run), never headless: look for it after each change of a shader.
- "Children name does not match parent name in hashtable" and "already has a parent" when jumping: the packs held the engine's own names ("@MeshInstance3D@4729"), and the running game gives the same
  number again. The builder now names every node. Packs up to BUILDER 16 still have them.
- `card_limit_test` needs `--quality=3` (4 checks fail otherwise); `destruction_test --what=wall` finds no free wall at spot_lugano_terminale, take ti_1_0_spawn_ligiaun.
- A trial of some tiles without the package `far` prints SCRIPT ERRORs from far_view.gd: not a fault of the change.

## The jet at 15 fps, and a card that is full (2027-01-02, for build 44)

- michi's log, build 41d: 15 fps at 515 km/h, 52 ms of steps in a picture, "step game" 10 ms a step. It was the jet's cannon: every round asked, in every step, for the place of every car along its
  whole line, and each answer was a linear search through the traffic. 34 rounds with a hundred cars each (firing along a motorway): 26.5 ms a step. Now `Traffic.along` sorts them by
  the way, a round looks only at those it can be near to, and the copy comes from a dictionary: 1.6 ms. Measured headless in the cloud with a made-up row of cars; the log does not
  say that michi was firing, the two wrecks and the rubble in it do.
- `jet_test --only=gun` in Agno never showed it (1.5 ms): a cost that grows with rounds times cars needs a test with many of both.
- Destruction asked for walls within `speed * 0.5 s`: 78 m for the jet. At most 46 m now.
- After a jump or the way back from the free camera the map of a "standing" car is read with 16 jobs at once: 14 to 21 fps for 15 s on the PC. Now only while the frames stay below 24 ms.
- The card went to 13.6 GB of 12.3 in a jump: the new map came while the old one was not given back. Now four frames' rest after `clear()`, and above 95 % objects further than 500 m wait
  (`card_full`), the far view stands there. A step taken back that is needed again within two minutes waits twice as long the next time, so it does not swing between 80 and 45 %.
  The effect on the card itself can only be measured on the PC.
- Via Ruvigliana, tiles (39,18) and (39,19): two frames of half a second on the PC (build 42, first pass: sync + rest, then physics 495 ms), 127 ms on the second pass. Not reproduced headless: carried
  over 1.5 km from (40,16) to (39,18) at 100 km/h no frame was above 41 ms and physics stayed at 0.3 ms, but that drive stopped before (39,19). Cause open.
- "RID allocations of InstanceE leaked" at exit came already in tests of 1 January, before build 42, and not in every run (0 in five tries at quitting during and after a jump, 97 in one older run
  of `jump_test`). It is written after the game has ended; cause not found.
- Rubble hung in the air although `Rubble._held_up` looked under it (build 42, a house after five blasts): it lay on floors of rooms made behind a hole, whose picture a later blast had cut while the
  floor's box stays for the wheels. `_floor_cut` compares the two. 7 such pieces before, 0 after (`tests/hanging_test.tscn`). A check that asks the physics only cannot see this: ask what is drawn.
- A piece with one corner over an edge counted as held: now two of its five places must be. `get_meta(name, null)` prints an error when the mark is missing, 5,325 times in one test: ask `has_meta` first.
- Panels and railings blown off had no "lies" mark and were never looked at again when they jammed, such as the white plate at the cornice. They have it now.
- 42 is not slower than 41d: paired runs on the PC gave 65 / 67.6 / 63.6 fps, and single runs differ by 2 to 3 fps. Compare builds in pairs of runs only.

## Rock and meadows of the mountains (2027-01-02)

Made after two pictures of the San Bernardino pass (tile (76, 160)), by rule for everything high up: `shaders/mountain.gdshaderinc`, `tools/make_crag.py`. No new zone packs.

- One rule (`bare_rock`: share of the map's rock layer around, steepness, altitude, noise) for near ground, blades and far view. With three rules grass grew on rock and the ground changed colour
  where the far view begins.
- Everything starts at 1,300 m and is complete at 1,700 m (`alpine`): the valleys keep their ground. Only the Rock layer looks new lower down too.
- The fine stripes on all slopes were in the normals, not in a texture: a 2 m height grid laid on 1.5 m squares has a beat of 6 m. The normals of four neighbours are averaged high up.
- Cliffs were a texture laid from above and drawn long. Now it is laid from three sides, in four sizes (12, 48, 192, 384 m).
- Far peaks looked like salt and pepper. First taken for too much contrast, then for too fine a size; the cause was the picture without mipmaps (see below). The 384 m size, read softer, stays.
- Light blue specks on far ridges were holes: near tiles and far ground fade into each other by leaving out opposite pixels, but they don't have the same height, and on a crest the one pixel
  could miss both. Now one is whole before the other begins to go (`fade_comes`, `fade_goes`).
- The layer Mud is not ground up here but the bed of the lakes: plants and meadow on it grew in the water.
- The map has birches and round bushes up to the peaks: bushes above 1,600 m are small spruces, no tree above 2,250 m (`TREES_END`, in three places: tree_library.gd, far_wood, mountain.gdshaderinc).
- A tree that is taken away keeps its number and gets a size of zero. Code that makes a body of it must skip it (`NearSolids.nothing`): a size of zero has no rotation.
- On slopes of 45 degrees two of the three sides lay over each other like a net: the exponent of the weights is 14 instead of 6.
- The jagged dark strip beside the line is the sloping edge of the road's own mesh where the ground (1.5 m squares) cuts it: that is in the zone files. The shader only gives it gravel (`lip`).
- Trying colours: `tests/far_wood_look --grass=3 --watch=<file>` loads once (4 minutes in the cloud) and then draws the list in that file again with the shaders on the disk.
  `look.tscn` with sky and clouds had not drawn after 7 minutes there.
- The wall beside the road had long folds, wished were small rough stones. No second picture was needed: `crag.png` once more at 6 m instead of 12, turned by 90 degrees, on every steep face
  (`cut`), with the large sizes weaker there. At 4 m it looked like gravel.
- Loose stones are part of the meadow's patch mesh (`GrassField._with_stones`, rank 2 and more) and cost no draw; the shader hides them below 1,300 m. Adding to a loaded mesh: set its tangents to null,
  they were made for the old number of corners and the mesh comes out empty.
- The road's side gets gravel with tufts of grass. The mesh has no value across the road (its uv are the map's), so "more grass towards the lower edge" can only follow the steepness.
- On the card the mountains cost 4 to 5 ms at 1440p (96 to 70 and 80 to 55 fps), and 0.5 to 0.7 ms in Lugano. What was wrong, found by reading:
  - `crag.png` was imported as Godot does it by default: no mipmaps and not compressed. Each far pixel read a texel of its own out of 4 MB, and that was also the salt and pepper of the far peaks.
    Look at the .import file of every new picture (`compress/mode=2`, `high_quality=true`, `mipmaps/generate=true`, `fix_alpha_border=false`), against one that is right (weather.png).
  - Rock and meadow were both worked out and then mixed, and under both the map's own layers, up to eight reads that nobody saw.
  - Each vertex of each blade read heights, layers and noise, also the blades that its rank hides at that distance. Now the rank is looked at first; that helps in the valleys too.
  - In town every pixel of the ground asked four layers whether they are rock, and every pixel of a road read two noises for its sloping side. Now a tile knows (`mountains`) whether it has any of that,
    and the noises are read on the slope only.
- Seen from the air (michi, build 45) the meadow repeated in rows, every 48 m: its noise was read at 12, 24 and 48 m, laid by the tile. Sizes that go into 384 a whole number of times make no seam, but they
  always come back together. Now everything seen from afar lies on the whole map (`origin_m`, set by WorldOrigin, and `on_the_map`), turned by two unrelated angles, in sizes that don't fit each other.
  Turning alone was not enough: the 19 m patches still looked like a weave as long as they were equally strong everywhere. The large forms now say where there are patches, and they fade from afar.
- The thin curved line across the same meadow was taken for a border of the sun's shadow maps. Five pictures with other bias, splits, reach and no shadow: the line stayed. It was a contour: the shortcut for
  cheap ground (`alps`) began at 1,700 m with another brightness. A shortcut needs a transition before it, and a curved line on a slope is first to be compared with the heights.
- The alps' blades cost more triangles than the valleys': grass grows on rock and gravel too, on every slope. Their levels change at 55 % of the distance high up (`reach` in grass_field.gd): San Bernardino
  6.6 to 4.6 and 14.2 to 12.0 million triangles. The slope's normal comes from the small copies of the picture (`soft_normals`) instead of four to eight reads.
- Cloth on a far slope seen from the road (upright and level threads, from 60 m on): taken first for the 1.5 m grain of the ground, which also repeated and now ends with the blades, but the threads stayed.
  They were on the screen, not on the slope: the slope shaded itself where the sun only brushes it, and the soft edge's raster made dots of it. Proof: more bias and it is gone. More bias for all would
  loosen the shadows of thin things, so only the high ground is lifted, and only for the light (`LIGHT_VERTEX`, `shade_lift`). Look at such a pattern enlarged, with the large forms taken out, first.
- Brown flat fields near the pass: small lakes that have no water in the packages, only their bed (the layer Mud). The pass's own lake has water. `bed` in terrain.gdshader paints flat Mud above 1,300 m as still water.

## The sun behind the mountains (2027-01-02, build 41d)

- The boat's spray was lit pink in the shade of a mountain: `shadows_disabled` in a shader switches off the shadows a thing **receives**, not those it
  throws (that is `cast_shadow`). It stood in spray, smoke, exhaust smoke and dust. Without it they ask the sun's shadow like everything else.
- The engine's fog does not ask whether the sun reaches it: `fog_sun_scatter` and the sky's colour in `fog_aerial_perspective` laid the evening's glow over
  slopes that stood before the sun. `world/horizon.gd` knows the line of the mountains in 256 directions (from `world/horizon.bin`, the highest ground every 96 m, made
  by `tools/make_horizon.gd` from the base's `far.pck`; make it again when the base changes) and `Daylight.seen` takes the glow away.
  14 ms on a worker, every 40 m. Checked: off Castagnola the sun goes at 19:22 summer time, San Salvatore stands 10 degrees high, as in the picture.
- The lake mirrored mountains only as far as the ray's 28 steps went (some hundred metres near the boat) and not at all in the outer 8 % of the screen: black patches
  with hard edges beside sky, and a straight vertical edge. Beyond the steps the line of the mountains says what is mirrored, softly.
- `tests/boat_water.tscn --ridge=1100 --hour=18.9` has a mountain 6 km away before the sun: seconds instead of the map's minutes.
- Two runs of the map at once, or the map and an editor import, are too much for 16 GB here: the kernel kills one. One at a time.

## Loading screens and the way back from the free camera (2027-01-02, for build 45)

- Every loading screen drew its map anew in each frame: 50,857 draw calls for the canton, 18,941 for a place, 45 to 50 ms, so the map loaded at 18 fps (found by the PC thread in the log: the same number
  of draws in 365 lines with no tile there). `MapSheet` now draws roads and names once into a SubViewport: 39 and 25 draws, 0.15 % of the pixels differ visibly. Godot keeps the list of a
  CanvasItem, but draws it again in every frame: thousands of lines belong in a picture or one mesh.
- 3D was off the whole time, as it should be. "draws" in the log counts the 2D of the screen too.
- A transparent SubViewport holds colours with their alpha multiplied in. Blended as premultiplied, it does not fade with `modulate` (only the alpha goes): `picture_over.gdshader` takes it out again.
  `MODULATE` is no name in a canvas shader of 4.8.
- The way back from the free camera took everything away and loaded it again. Now what both places need stays (up to 7 km). From 1.2 km it took 4.1 s headless; the gain from farther away is not proven, the PC must tell. In the first version the
  guess was that tiles were still waiting to be freed after the flight: counted, there were none.
- `TicinoWorld.clear()` freed 47,000 nodes in one frame (2.7 s on the PC), and new ones came before the card had given anything back. Now they go 20 ms a frame behind the screen, and nothing new
  starts until they are gone.
- The same jump took 7 s in one run and 13 in the next, with old and new code: the loading screen waited until no fine level was missing anywhere, and every tile that came meanwhile brought new ones.
  It waits for those nearer than 500 m now (`Levels.missing_here`); three runs then ended with the same 376 tiles. Measure a time twice before calling a change faster.

### The dark night of Agno, and the shade on the roads (same day)

- The ground had twice the light of the owner's picture, and the towns' glow reached halfway up the sky: `NIGHT_LIFT`, the moon and the sky's `towns()` are down.
  Half the light alone changed little: auto exposure opened by 1.45 and took it back. At night it may open by 1.1 only.
- By night the eye sees no straw: grass and meadows turn dark green in the shader (global `dark`).
- Lamps of a village on a far ridge, one behind the other, added up to one white patch: far ones have weaker cores and no white in them (`lamp_halo`, `far_lights`).
- Cars and bikes throw the red of their rear lamps on the road (`NightLights._tail`).
- The darker asphalt (0.060) made the shade on roads nearly black and blue: 0.079 now, more of the sunlit ground's light in the shade (`FILL` 0.50), less of the blue sky's.
- The middle of Lugano no longer fits into the cloud's 16 GB with the software renderer: Melide and Agno do.

## The windows at night (2.1.2027)

- **Houses near by were dark at night.** Only windows whose material the map calls lit (`bld_house_lit`) shone: a few per cent of the houses; `bld_openings_lit`, the
  town blocks (`mp_citta_*`) and every hand-made place had none. A wrong belief in `surfaces.gd` hid it: a comment said that build_pack.gd does `bld_openings_lit`.
- Now each window decides for itself in the shader (`home_light.gdshaderinc`): from the uv and its change to the next pixel it finds the middle of its window in
  the world, and from that place come the numbers for lit or not, colour, drawn curtains, stairwell. `HomeLights.SHARE`: how many by the hour. No new zones, no lights.
- A number that is rounded from a place jumps when the last digit does, and a window flickers: the numbers here go up and down without a step (`there_and_back`).
- `HomeWindows` lists the windows of 142 materials of the hand-made houses. It was made by running the `textures()` of the map's steps and keeping each cell of which 18 % or
  more is a pane (dark, blue a tenth above red). An atlas that changes needs its row again; about 25 mostly of shops in the Malcantone are missing (they stay dark).
- `const X: Array[PackedInt32Array] = [[...], ...]` gives arrays of which only some have their content when read at run time, without an error. A plain `const X := [...]` works.
- `Game.option` cuts at a second `=`: a `--list=` with `hour=22` in it must be read from the arguments themselves.
- `tests/windows_look.tscn`: the tiles round one place at night in a minute or two, also in the centre of Lugano, whose whole map does not fit into the cloud's memory.
  `--find=zurigo` prints where the meshes of a name are, `--count=1` the triangles by material.

## Morning in Bioggio, rear lamps, the bus station at night (2.1.2027)

- michi's target picture (town from above, 8:40): the yellow-brown veil came from `fog_sun_scatter` (0.04, now 0.010) and from a sun tinted yellow up to 45 degrees; the
  tint is now for the last hour only. Deeper sky overhead while the sun is low: measured against the target, within 10 of 255 in six heights.
- Shadows in Ultra reach 1300 m while the sun is between 14 and 27 degrees (`Daylight.LONG`), before 500 m: from above the far town looked flat. The cost on a card is NOT measured.
- One pixel without a number (NaN) is a black point with a white spot many metres wide round it, through the glow. Seen at a fixed place in Bioggio by day. The end of
  `world.gdshaderinc` now catches normals, colours, light and roughness that are no numbers. Clamping the vertex colour of the shop windows or repairing the normal at the start
  of `fragment` did not help, the exact source is not known: the painted test said ALBEDO, of a pixel at the edge of a far, tiny triangle.
- Wasted an hour: shadows seemed to be missing in the test scene. They were there, only pale: this scene has no indirect light (`light_field.gd`), which makes the shade darker. Judge
  the shade only in the whole game.
- Cirrus drawn with threads of slope and curl looked like worms. The old straight threads, torn by soft tufts and with coarser mipmaps (finer ones gave steps like a comb), do.
- The red of the rear lamps was a narrow cone: a round spot with a dark gap behind the bumper. Now wide, pointing almost straight down, a third as strong.
- A broken right headlight put out every spot light of the car, the rear one too, and a broken tail lamp none: `NightLights.broken` is the list of CarDamage now, half the light a lamp.
- The Pensilina in Lugano was black because the zone has no lamp within 30 m. `NightLights.HANGING` and `POSTS` add some by tile; a post gives way to a lamp of the map within 18 m.
  Left out of what breaks: the posts have no collision.

- PC, build 45: driving 3.4 s after leaving the camera 5 km away (44: 24.3 s), 5.9 s from 10 km, highest 93 and 96 % of the card. But the details never came back: a step was taken back only 7 % below its mark
  for 30 s, and after jumps the card stays at 87 %, because half empty blocks count as full. Now the marks are 89, 92 and 94 %, a step comes back 1.5 % below its mark after 20 s, and nothing is
  judged until 12 s after a loading screen unless the card is over 100 %. What keeps it from swinging is only the longer wait after a step that came back too early.

### The look of a new zone stopped the game (2027-01-02, repaired for build 46)

`World._files` listed the materials of a zone again for every tile of terrain that asked before the zone's look was there: 82 ms each
in Lugano (35 ms the folder of 1,711 files, the rest comparing names), four tiles at once were a picture of 349 ms. `_zone_shader` then
did it once more and filled the table of materials (28 ms). Now `_look_of` / `_make_looks` make the look once: list, pictures and table
in a worker, the materials at most 2 ms a picture. tests/zone_enter_test, from ti_0_0 towards ti_1_0: longest step of the map 187 to
11 ms, three pictures over 60 ms to none. My first guess (the joining of the pictures) was wrong: time the parts before changing them.
Under the start video: the jump (0.2 s in one piece) now comes before the video begins, the ground's grids are made at the start;
longest picture 349 to about 50 ms in the cloud, headless. What is left is the video itself: 1080p at 60 pictures a second takes 20 to 30 ms
of each picture there while it catches up (slow_frames shows it under "sound", the script before it in the tree).


### The build is packed as .tar.xz (from 46 on)

45b: zip 474 MB, .tar.xz 399 MB for the same files (the project folder refuses files over about 500 MB). Windows' own `tar -xf` reads it
(tried with a sample on 2027-01-02). Packing takes a minute and a half in the cloud. Run zone_enter_test alone: beside other tests it
fails on time (65 ms, alone 23 ms).

Headless with `--slow=60` and the exported order of the start: under the video three long frames, 168 ms (the jump), 345 ms and
180 ms (`World._start_jobs`, where the first tiles of two zones are ready). The suspect is `_zone_shader`, which makes the look of
a whole zone in one piece on the main thread; not measured line by line yet. `world.gentle` does not reach it, it only limits what is
added. The same piece of work would also be a hitch when driving into a new zone. Next step: time its parts, then spread them.
- michi found the shade too light (2.1.2027, build 45). Measured on the card in five places with a dial between today's values and those of f5792a2f: seven tenths of the way it is (FILL 0.33,
  share 0.72, sky light by day 0.725, AgX contrast 1.25 with a low sun). Lawn in the shade at 8:39 in Bioggio 44 54 22 to 32 42 16 (target 28 36 14 to 34 40 16), road in the shade at the
  Pensilina 49 57 67 to 39 48 60. All the way would be 34 44 57 there. Sunlit roads (102 to 127, target 75 to 95) hardly move with it: that is the asphalt, not the shade.
- Shadows to 1300 m against 500 m cost nothing on the card (8:39, Ultra, 1440p): Bioggio 55.7 and 54.7 fps, centre of Lugano 45.3 and 45.5. Lugano is slow at that hour either way;
  the shadow map is 4096 there now, as in the evening. Its gain in the morning is not measured yet.

### After a step of the card limit near trees were missing (2027-01-02, build 45b, repaired for 46)

TreeField makes its lists for one detail distance, and nobody told it when CardLimit changed that distance: a car that stood still had lists for
the old rings. From 1.0 to 0.45 22 of 24 near trees were missing, from 0.45 to 1.0 58 of 64 (tests/tree_step_test). Now the lists are made for
both distances, and the shaders change over only when `TreeField.fits`. A Vector2 holds 32-bit numbers: 0.8 came back as 0.800000011 and
`<=` never was true, so compare with a little room.

### The card after two ways back (2027-01-02, build 45b, cause not proven)

Same place, before and after: card 9,185 to 11,183 MB, pictures and buffers the same, 63 to 53 pictures a second at shorter details.
Counted in the cloud: what the game holds is the same to 1 MB (`card_memory --way_km=10`), what is drawn is the same (nodes in
range, by kind), and with Vulkan the card's number comes back (3,568 and 3,623 MB). So nothing is kept and nothing is drawn twice; what is left are holes in
Direct3D 12's blocks. The slowness came after a peak of 99 %: the guess is that Windows moved blocks off the card then and they
stayed away. Remedy for 46: the details go shorter during the loading screen already, above 93 %. To be measured on the PC by the new lines "card: ... without the old map".

### Nothing loads under the start video

On a hard disk the first 1.6 s of the video had pictures of 1.0 to 4.6 s, and 6.5 s of video took 18 s, also with small loading steps. The map now begins to load
when the video is over (`Game._watch_intro`).

- Lit windows in blotches like camouflage (arched windows of the hotel in the centre of Lugano): their panes are drawn grey-green, blue only 1.14 times red, just at the limit that tells a
  pane from a frame, so the noise of the picture decided. 166 of 712 windows have such grey panes: in `HomeWindows.CELLS` their kind is a quarter more (1.25, 2.25, 3.25) and the limit lower.
- Frame rates: the game lowers its detail distances when the card's memory is full (96 %), so two places measured one after the other in a start can't be compared. Print the detail share.

**What the PC said about 46a (2027-01-02).** The last long picture under the video (2.7 s) stood under "sound" in slow_frames: that is the video player itself,
which reads its film from the hard disk. Now the film is read once before it begins, the tree is paused under it, and it waits for the sheet of Ticino (at most 5 s).
Trees: right. Card: with the same buffers (about 300 MB) 1.4 GB besides pictures and buffers after the first jump, 4.1 GB after the long flight: holes, to
look at for 47. After a step from 45 to 62 % the game fell from 67 to 44-59 pictures a second, but nothing is drawn twice: 8,752 draws at 45 %, 9,660
at 62 %, 10,866 at 100 %. Physics steps and scripts got 15 to 50 % slower too, which the details don't touch, so other work on the PC is likely. Until that is measured alone the
details come back only below 80 % of the card, or at a jump, which starts with all that was chosen.

### Things lost from a tile: two nodes with one name (2027-01-02, seen in build 46a, older than it)

"Children name does not match parent name in hashtable, this is a bug", then "Can't add child ... already has a parent", five groups in Lugano. Not threads:
the packages are saved with the engine's own names ("@MultiMeshInstance3D@4711", 42,557 of 43,049 names in a quarter of Lugano), and a node added without a name
gets class and running number without a look whether that is taken. When the counter meets a stored number, one of the two falls out of the tile's list:
not drawn or standing with the old parent. So it came by chance, later in a long drive. Every node that the game adds to a tile out of a package now goes through
`TreeLibrary.named()` (far trees, wood shade, hedges, railings, trees drawn anew). `tests/names_test` puts the counter right before the stored numbers:
3 of 1,707 things lost before, 0 of 13,308 after.

Island posts stayed in the air because their solid box still stood in the island's ground (40 cm stay there); the box now begins above it (from 4daad4e6, without the tank).

## The tank (2027-01-02)

- It is a `Ride` with a `Mover` on the game's own body (56,000 kg): `Destruction` reads mass, speed and size of `game.car` and needs no second way in. `Ride.board()` switches
  the breaking of houses off, as the jet needs it; the tank switches it on again after `super()`.
- A test that runs with `--script` is compiled before the autoloads exist: anything that reaches `Driving` or `Graphics` (every `Ride`) fails with "Identifier not found: Driving".
  Such a test needs a scene (`tank_test.tscn`).
- The idlers must see an edge before the hull's box meets it. With rays straight down from their axles a step of 0.9 m stopped the tank dead. Now they also look 0.2 and 0.35 m ahead,
  from 0.35 m above the axle, and the lower box of the hull is shorter than the tracks.
- Tracks that turn slide sideways: the tank turns with about 60 % of the speed that the two belts differ by, so `SPIN` asks for more than is wanted.
- `np.convolve` with a window of 26,000 samples takes minutes for a few seconds of sound: `recordings.steady` goes by the spectrum now, same result, 2 s for all of the tank's sounds.
- A car of the traffic that was only touched drives on after 2.5 s and its body is freed: a test that holds on to one must set `pushed`.
- bpy: a turned part whose outline does not close at the axis was capped; rings (tyres) need `ring=True` in `lathe`, or the wheels are black discs.
- The gun's smoke was made of puffs at first: outside the game, without `surface_noise`, they were round balls, and the star of the jet's cannon looked drawn. It is one volume now
  (`muzzle_blast.gdshader`): a box, 32 to 44 steps, shapes that grow with the age, the noise carried along with the gas. `LIGHT_VERTEX` must be set to the cloud's depth, or the light is that
  of the box's far side. Not measured on the card yet.
- `ps aux | grep "[G]odot_v4.8"` kills its own shell when the same command line holds the path of Godot further on.

## The recorded voices (`godot/voices/`, 2027-01-02)

- 466 lines one by one would have been 466 calls. Instead about 30 lines of a voice go in one text with `[pause]` between them (2,000 to 2,500 characters, 2 minutes), and are cut here. Same cost,
  the voice stays the same through the batch. Lines without a direction first: a `[shouting]` holds until the next direction.
- The times of the words that the service gives back come for some takes only (one of eight). A recogniser on the own machine gives them for all: parakeet-tdt-0.6b-v3 int8 with sherpa-onnx, its
  model is a GitHub release (Hugging Face and OpenAI's models are blocked in the cloud). The service's own transcription costs 5 credits a second, more than the speech itself.
- Each cut line is heard again. Wrong are only odd ones: dialect, and lines of one or two words ("Un buco." came back in Cyrillic) lower the likeness without a fault.
- The recogniser writes numbers in digits, so a line that ended in "Ottanta." lost that word to the next line. `cut.py` turns digits back into words before it compares.
- Loudness: one voice is 9 LU from another, and a whisper 20 LU under a shout of the same voice. Half of the difference kept was still too much (a muttered line at -26 LUFS): now at most 2.5 dB.
- The first version of `batches.py` read only `lines` of `lines.json` and left out the 72 lines of the `scenes`. The cutter did not stop, it put wrong words under the ids; the check by hearing showed it.
  Count the lines against the script before generating.
- Previews of designed voices lie on a host that the cloud cannot reach, and as links in a page they did not play for the owner. What works: save the design as a voice, generate one real line, put
  the file into the page. Generate calls take the text only inline, so compare the charged credits with the length `batches.py` prints: equal means nothing got lost on the way.
- A file in a folder that `DirAccess` lists must be in the pack under its own name: `importer="keep"` and `include_filter` (checked with a small project, `--export-pack` and `--main-pack`: all found and opened).

### Build 46, the last points (2027-01-02)

- **Details stayed at 45 % after two ways back.** A step only came back below 80 % of the card, but the number stays at 90 % there (blocks with holes). Now one step is tried where the number
  has stood still for 30 s and is 2 points below that step's mark; if that was too much, not again before the next loading screen. Not seen on a card yet.
- **9 s of standing still in a new build.** 122 pipelines drawn, 351 surface, 178 special in one picture, at the first jump behind the sheet; the start's own first picture took 0.3 s, and after it the game believed
  that the slow one was over. The sheet now also says at the next place that it takes long (after 46).
- A test series needs its own folder in each script: three tests ran 200 s in a folder without a project, with full use of a core and no result.
- Exported starts beside three other games run into their 45 s limit (exit 124): first look at what else runs, then at the build.
- destruction_test --what=island: pieces of a wall and short stumps may stand upright; only metal longer than 1 m counts as a post.
- The tank stays stuck in one house at Magliaso (tank_ride_test, a solid body near a sign that belongs to no known wall); jet_test --only=gun failed one time in three (wreck 17 m over the
  ground below it, not looked into).
