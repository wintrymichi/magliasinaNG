# texgen: the surface textures, drawn by Rust

A command line tool that draws fine relief, roughness, shade and weathering out of noise and rules. It reads no picture, so what it
makes is ours. It runs before a build; the game itself has no Rust in it.

```
cd godot/texgen
cargo run --release -- ../game/textures --preview=/tmp/preview     # about 30 s on four cores; the preview is lit, for the eye only
cargo test                                                          # no seams, neutral from afar, same bytes every time, sizes that fit the map
```

| File | Content |
|---|---|
| `../game/textures/surfaces.png` | 8 layers of 1024 x 1024 one under the other: normal x and y (OpenGL), roughness, shade |
| `../game/textures/walls.png` | masonry and concrete of the walls along the roads, 12 layers of 4 m (`src/walls.rs`): normal x, y, tone, number of the stone (0: a joint). `--only=walls` writes this one alone. BeamNG's pictures are baked from it (`beamng/pipeline/wall_looks.py`) |
| `../game/textures/weather.png` | clouds of light and dark, stains, streaks down a wall, moss: a channel each |

- `src/noise.rs`: noise and cells that wrap at the sides. `src/field.rs`: relief to slope and hollows, things strewn about.
  `src/surfaces.rs`: the surfaces, one function each; the list `ALL` is the order of the layers.
- Every channel of a layer has the mean 0.5, "changes nothing": far away, where the mipmaps leave only the mean, the surface is what it was.
- Sizes must go into 384 m a whole number of times (the scene's origin moves by tiles).
- In the game: `shaders/detail.gdshaderinc` lays them by the place on the map and says how strong each is; `world/surfaces.gd` says which
  material is what kind. The zone packs know nothing of it. Menu: "Rilievo e usura delle superfici" (off in Bassa).
- A new kind of surface: a function and a row in `ALL`, the same place in `KINDS` and in the lists of the shader, `slices/vertical` in
  `surfaces.png.import`.
- On the graphics card: 12.6 MB in all (BC7 with mipmaps), once for the whole map.
