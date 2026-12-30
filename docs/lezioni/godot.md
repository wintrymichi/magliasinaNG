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
- A new `class_name` is unknown to `godot res://scene` until `godot --headless --import` has run once ("Could not resolve
  external class member").
