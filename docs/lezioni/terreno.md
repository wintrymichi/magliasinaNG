# Terrain

Terrain heights, carves, layers, lake and yards on the terrain.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Who writes terrain heights

- Terrain heights are written in several places, in this order: the road carve override (`terrain_override`,
  applied as the height under and one terrain step around every paved mesh), the posts (walls.carve_terrain +
  adjust_terrain_roadside, water.lake_bed, rivers, railway.carve_terrain), then `min(H, override)`, then the
  finish steps `unpaved` and `paved_edges` (network_mesh.block raises ground up to EMB_MAX). Fixing one of
  them repeatedly let the same teeth come back from another.
- To find which step made a spike, compare in a small window: the final `.ter` (uint16 at offset 5,
  Z0/MAXH from the terrain json), `work/terrain_heights.npy` (stage terrain), the DTM, and the override
  stored in `work/roads_state.npz` (`ov_i`, `ov_v`). Only then change code.
- The override raises terrain, not only lowers it: a pavement on top of a retaining wall raised the vertices
  one ring beyond the wall carve to pavement height (single white teeth beside the railway under Magliaso,
  about 2500 over the map). walls.carve_terrain now lowers that ring on the low side of a wall.
- Do not tell the side of a wall from a vertex's own height: the DTM smears walls into slopes. Read the
  ground a few metres out on both sides (walls.wall_side), and read beyond any vertex that may itself be raised.
- Anything that raises ground near the railway must respect its bed (railway.bed_fn, network_mesh rail caps).

## Lake, yards and bare layers

- A height band is not the lake: network.LakeCut cut every dtm05 cell between lake level -2 m and +0.15 m out of the
  surveyed paved polygons, and the floor of the Tresa valley below Ponte Tresa (268.6-270.5 m, lake 270.48) lost its
  yards and roads (about 1,800 4 m cells, network_holes 418 -> 1417 in the bridge thread's test build, 2026-10-21).
  Cut only the low patches that touch the surveyed lake (MU specchio_acqua), and check a lake cut by the area it removes.
- The "grey-blue flat surfaces without texture" of the review (0205, 0207, 0410, 0473, 0485, 0493; two were reported as
  water planes) were no mesh at all: the terrain layer Concrete (classes edificio and bacino_idrico) where no building
  stands. terrain_colors.py measured Concrete on the open ground of those cells, which is the water of pools and basins:
  151,165,165, grey-blue, and the orthophoto base map made it bluer still. 36.6 ha of it lay bare (houses built into a
  slope, buildings missing from swissBUILDINGS3D, basins). Before calling a flat surface "water" in a screenshot, look
  for a water mesh there (level_objects/Water) and read the terrain layer: neither showed water at five of the six.
  Fixed by the finish step bare_concrete (nearest non-Concrete layer where no solid mesh touches it), a fixed Concrete
  colour in dati/terrain_colors.json (terrain_colors.FIXED) and no orthophoto base map for Concrete.
- The Swiss survey stops at the border, which runs along the Tresa: where the river is all in Italy the water ended
  in a point (0391) and the bed went on dry under forest floor. rivers.osm_channels adds the channel along OSM
  waterway=river outside the survey (lowest ground of each cross-section + CHANNEL_DZ). Tested in the cloud only by
  emulation on the released level (the .ter as the DTM, the existing water as the survey): with CHANNEL_DZ 0.6 and no
  opening it also took ragged patches of the flat ground beside the Tresa below Ponte Tresa; 0.45 and an opening of
  2 cells left one small low patch. Check the build log's osm_channels / ha_osm_channels and the river near
  (-2250, -1060) in the first build with it.

## Finding things on the terrain

- A 3x3 median "tooth" scan near the roads found 28,000 vertices, mostly in villages (yards, sidewalks): not a way to find
  a place from a screenshot. Find it from the video it came from (frames, then the road and the railway beside it).
- Checking these in the cloud: probe the level for terrain layers and mesh materials near a point (layer counts +
  mesh area per slope band) before guessing; render3d (no orthophoto) draws the terrain in the layer colours and the
  skin with its vertex colours, so it reproduces the pale skin. Rerunning steep_skin on a released level lowers the
  terrain under the old skin a second time (changed_max_m 4 m): fine for renders, never for a release.
