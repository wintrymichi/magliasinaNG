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
- `tests/look.tscn` takes many pictures (hour, quality, place) in one start; `tests/sky_look.tscn` only the sky, in 15 s.
