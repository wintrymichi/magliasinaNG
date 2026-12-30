# Godot (godot/): lessons

One section per part, so that threads working side by side do not collide.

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
- Sound loops: made with whole engine cycles and filtered in the frequency domain, so the end is the beginning. The Ogg has 0.1 s
  of the end before the start, and Godot loops from there (`loop_offset`), away from the unsettled first block of the codec.
- The first exhaust loops were nearly a sine (99 % of the energy in the firing frequency, peak only 1.8 times the rms): the pulse
  was too round. A steep front (0.07 ms) and a silencer that closes later gave them overtones.
- All sounds are loaded when the game starts, because a `load()` during the map's threaded loading can wait for ever.
- Headless Godot mixes audio: `AudioEffectRecord` on the Master bus gives a WAV to measure (tests/sound_test.gd). Levels
  and spectra were checked that way; only a person can say whether it sounds good.
- With a real-time clock the audio of a `--fixed-fps` run is wrong: run sound tests without it.
- drive_test's driver follows the asphalt blindly: after any change of the car it may hit a wall that it missed before (Magliaso,
  29 s). It now prints what it hits; look there before blaming the physics.
