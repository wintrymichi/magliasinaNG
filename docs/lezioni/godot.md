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

## Licences and free assets (`shared/asset_map.json`, `shared/assets/`)

- **The first push of a branch cut from `ticino` can start about 17 workflows** (release.yml, zone_build.yml, swap_buildings.yml...): when the remote branch still
  stands on main, the push contains every file that differs between main and ticino. End the first push with a commit that has `[skip ci]`.
- Magliaso stands at about (1474, -901) and the core of ti_0_0 starts at y = -891: 1 km² there needs ti_0_0 **and** ti_0_m1.
- Of the 992 materials of the two zones, 43 use a file of the game: 30 wholly, 13 only through a detail map (keep our texture, drop the map).
- `baseColorFactor` in BeamNG is linear, `color` in `materials.json` is sRGB: convert, or the asphalt gets too dark.
- polyhaven.com and ambientcg.com are blocked in the cloud container (403).
- Leaf cards on one two-sided material went black at the edge of the crown: the engine turns the normal of a back face round. Two cards
  back to back with the same normals, culling on (`Part.card(both=True)`). Grass cards showed a line above the blades: the texture repeats, keep v off 0.
- A texture of a new zone is not cleared until its writer has been looked at: add its family to "textures" by hand. The test
  `test_writers_of_cleared_textures_read_no_new_picture` fails when a checked writer starts to open pictures.
