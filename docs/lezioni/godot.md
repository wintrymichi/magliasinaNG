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
- The level's normal maps are BC5: the third channel reads as 0 and must be made again (`materials.normal`). They are OpenGL (green up) already.
- Mesh names once held the `+` of the shape names; `shared/assets/check.py` refuses it, so `mesh_id` drops it.
- A package of one tile (Airolo) shows windows without their house at its edge. Likely cause, not proved: the walls belong to a neighbour tile.
- The level's asphalt has a mean of about sRGB 150 on purpose: a road that looks white means the light of the scene is too strong.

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
