# Lessons: the Godot port

One section per part (exporter, game, sync, licences); short entries: what went wrong, why, what to do.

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
