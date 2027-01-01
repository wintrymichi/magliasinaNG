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

## Terrain textures and layers in the game's shader (2026-12-24)

- **The size of a terrain texture counts SQUARES, not metres** (baseColorBaseTexSize and the others: shaders/common/terrain/
  terrain.h.hlsl divides the position in squares by it; johnson_valley: 4096 squares of 0.75 m, size 4096). Ours said 12288
  (metres) for 8192 squares: from v3.0 on the base maps were drawn 1.5 times too large from the south-west corner. Nobody saw
  it while every layer had a colour of its own; since v3.4 wood and meadow share one map (edge_blend) and a meadow whose
  place fell on a wood in the stretched map was BLACK. The first explanation (the textures subtract a fixed amount) was only a
  part of it: before explaining a colour, compute it for a few places and compare with stills of the game.
- What one sees is base + (macro - 0.5) * 2 * strength + (detail - 0.5) * 2 * strength, the base in linear light. The
  game's textures are not neutral (t_macro_grass takes 0.055 off, t_macro_forest adds 0.13 of red): two layers with one base are
  two colours. ground_colours gives each its own base map so that they meet in one.
- The layers are blended from vertex to vertex: a paved vertex hidden under the edge of a road, a yard or a house shines out up to
  1.5 m beside it (the pale smears of screenshot 6). one_ground gives such vertices the nearest natural layer.
- The game splits a terrain square along 00-11 where row ^ column is even, along 01-10 where it is odd (corner = row, column).
  Anything computed "on the terrain" with one split for all squares is up to decimetres off on a slope.

- More of that shader, measured on game photos (0.41): only the BASE pictures are flipped north-south, the detail and macro ones are
  not; the green of a detail normal is negated; the relief comes out about 1.4 times as strong as in a plain light sum; a size
  is read as a whole number; at most 4 layers per pixel and 32 materials per terrain (the Malcantone has 29).
- The projection is from above: a picture is stretched by 1 / cos(slope). useSideProjection does nothing in the v1.5 renderer.

## Finding things on the terrain

- A 3x3 median "tooth" scan near the roads found 28,000 vertices, mostly in villages (yards, sidewalks): not a way to find
  a place from a screenshot. Find it from the video it came from (frames, then the road and the railway beside it).
- Checking these in the cloud: probe the level for terrain layers and mesh materials near a point (layer counts +
  mesh area per slope band) before guessing; render3d (no orthophoto) draws the terrain in the layer colours and the
  skin with its vertex colours, so it reproduces the pale skin. Rerunning steep_skin on a released level lowers the
  terrain under the old skin a second time (changed_max_m 4 m): fine for renders, never for a release.

## Water you can drive into (step `acqua`, 2026-12-28)

michi: "it was not even water, you could go into it". Causes, measured on v3.6.3 and the Ticino zones:

- A `WaterBlock` holds water only from its surface down to `scale.z / 2`. Ours were 1 m high: half a metre of water over a bed 6 m deep, then air.
  Now `water.THICK` = 16 and `acqua.blocks_down` gives every block twice the depth of its deepest bed.
- The rivers were translucent meshes with no physics. Now `River` objects (nodes x, y, z, width, depth, normal) from 4 m of width (6 m in the
  zones, whose Rivers all stand in the one base scene); the sheets stay for the narrow brooks. The bed is dug 0.35 m at the bank, up to 1.6 m.
- `rivers.py` took the water away under the whole rectangle of a lake block: the last kilometre of the Magliasina and the Vedeggio were dry gravel.
- Small lakes (Muzzano, Origlio, ponds) had none: `water.build` fills the largest lake only.

Mistakes on the way:

- Gravel in a hollow is not always a bed: on the Gotthard it is scree, and "rivers" hung up to 137 m over the slope. Gravel on ground steeper than
  `SCREE` is out, and a stretch whose water stands over its bank (`SPILL`) or whose ground climbs (`CLIMB`) is dropped.
  Check a new zone by measuring the water against the higher ground 0-6 m beyond the edge.
- `zone_steps.PLACES` is no list of small places: `ristoranti` and `benzinai` have one box over most of the Malcantone. Used as "do not dig here"
  it left 13,000 vertices dug instead of 207,000, and the gravel stood out of the new water. Boxes over `PLACE` are ignored.
- A lake under a river sheet (Origlio) became a "river" 130 m wide with corners: `pools` finds flat compact patches first.
- The longest way through a net of streams goes down one and up another: cut it at its lowest point (`valley`), then make it fall.
- Rivers before small lakes, else wide reaches of the Tresa become staircases of WaterBlocks.
- `region.unify_water` must not lay the small lakes (`Laghetto`) on its 25 m lattice, and keeps the deepest block's height.

- The number of Rivers in the Ticino was first put at 2,300: six zones cut at their cores give 279, so up to 4,000 for the 87. Those under 20 m
  of width are now made round the camera (`ticino/rivers.lua`, 5 to 13 at a time in the places tried), some 700 stay in the base scene.

Not seen in the game yet: buoyancy, current, look of the `River` joints, `Sim.deserializeObjectsFromText` with a `River` (used for GroundCover on
the main PC, never for this class), fps.
- `ter.lay` holds 255 where the ground is opened (tunnels, car parks): a table indexed by layer needs 256 entries. dirt_roads passed on three
  levels and stopped in Lugano after 25 minutes (IndexError 255, 2026-12-28). Try a new step for all zones on ti_1_0 or ti_1_m2 too, which have holes.

## Ground that comes out of roads, tracks and roofs (steps `low_tubes` and `clean_ground`, 2026-12-31)

michi on Lugano: "il terreno che salta fuori ogni tanto". Measured on the finished ti_1_0 (points every 0.5 m, ground over what is drawn by more than
4 cm), before and after the two steps: asphalt 7,650 -> 1,096 m2, tracks 8,310 -> 219, roofs not wholly buried 16,400 -> 1,646, single
vertices more than 1 m over all round them 444 -> 104. 274 s on that zone with 3 processes, 801,000 vertices (median drop 15 cm).

- Cause, the pipeline's and so BeamNG's too: `terrain_spikes` and `wall_teeth` run before `one_ground`, which fits the ground again, and before the
  places made by hand, which bring floors of their own. Running `terrain_spikes` again at the end is not enough (466 -> 157 spikes: it leaves every
  vertex near a mesh alone). A step that repairs the ground belongs after the last one that writes it.
- The mounds of rock on the platforms of the station and before the cathedral were neither terrain noise nor `steep_skin`: `tunnels.mound` covers a tube
  that is not deep enough, and every railway tube is 6.3-7.3 m high, the funicular's too. `low_tubes` presses the tube instead, only where the mound
  buries a street or a square. Without that condition it also took 22 good hillside portals, down to 12 m under their ground.
- The ground without a mound is a grey opening with a window wider than the mound (15 squares): it leaves slopes as they are.
- Lowering a blade of ground before a wall can bare the wall's own foot (a hole under the round wall at 6795, -840): never under the lowest point of the
  wall there.
- Both diagonals count: the game cuts the squares along alternate ones, Godot always along the same one. `clean_ground` looks at the higher of the two.
- Measuring: points outside the terrain window were clamped to its edge and gave "paths hundreds of metres under the ground" on Monte Boglia. Take what
  is outside as a hole.
- A big flat roof "floating" over its house (Trevano, 7127, 4833) was only the gap between wall top and roof in the mesh: look at a picture before
  calling a measure a fault.
- `drive_check` after the steps: no void on 461 km, 72 small events instead of 66; the new ones are meshes and ground that meet at the threshold, the
  pictures there are the same as before.
- `wall_teeth.forest_changes` takes the place of the ground from the configuration (`MAGLIASO_ZONE`): run with `--level` of another zone it moved 4 plants
  of 1.7 million and said nothing. `clean_ground.forest_changes` takes it from the level. A step that runs before the slice (`ticino_all.yml`) must read
  everything from the level.
- `low_tubes` first pressed every tube with the floor of the last one of the zone (a function made in a loop that read the loop's variables later): the
  station, last of Lugano, looked right and hid it, the funicular by the cathedral kept its vault. Look at more than one of the things a step changes.
- A cap of `tunnels.py` over the holes beside a tube (`mp_steep_bank`) is ground: when the terrain goes down it must go down too, or flakes stay over the paving.
- A roof dug out of a heap of earth (a building site when the ground was measured) lay in a trench: `level_mounds` takes the heap round it away too.
- `ground_check.py` measures a finished zone (ground over asphalt, rails, roofs; feet of walls in the air; spikes) and lists the worst places
  (`--places`). The swap runs it before and after `low_tubes` and `clean_ground` and puts the old ground back where it got worse on balance (`reject`):
  "no value may grow" was too strict, 65 m more of feet in the air stood against 5,600 m2 of ground gone at the Gotthard.
- First on other kinds of zones: the vertices of a rock face stand out by metres and are no spikes (Val Bavona lost up to 40 m of rock: `CLIFF`); a wall's
  foot must keep the ground it stood on (`feet_back`: 900 m of new gaps without it); a track on a bridge or a wall has no `mp_ballast`, its floor is
  `mp_rail_deck` (Giornico, -1933, 48012, stayed under the grass).
- `level_mounds` dug out terraced gardens on the slopes over Locarno (-5513, 20618; 118 "heaps") and left the feet of pillars standing as spikes 5 m high. The one
  true heap (Lugano, 8139, 5440) buries 740 m2 of roof with hardly a wall round it: now 150 m2 at least and walls at less than 10 % of the ground round it.
  The measure found it (`worse: spikes`), then a picture. A rule made for one place needs a run on zones of another kind before it is handed over.
- `feet_back` first knew only the walls of the survey and the generated houses: under the new hand-made houses of Via Zurigo in Lugano (6401, 2404) the ground went
  2 m below a foot. The shapes of hand-made places keep their ground now, and `ground_check`'s `gap` counts them.
- The last pass of a chain of corrections leaves single corners up: `spikes` runs once more at the end.
- Teeth of ground before the tall walls of the railway were the plainest fault of the valleys (Giornico, -1910, 48057): the same rule as in Lugano took them away.
- Still wrong: a patch of rock where the paving of the square before the cathedral of Lugano has a hole (6142, 1568); a small house that stands on a
  track (Giornico, -1874, 47934).

## The ground at fronts and at free edges (step `calm_lines`, 2026-12-31)

- Ground that climbs up a front of a house (over 0.8 m) goes down, except where a wall stands between.
- Under the free edge of a yard, path or pavement that hangs in the air the ground comes up, 1.6 m at most and never over the lowest edge near by. The
  first version took the highest edge and piled up 11 m.
- Only edges that hang 0.15 m or more count. With 0.08 m the step touched 180,000 ground points in Bosco Gurin, where the paths were fine already;
  with 0.15 m it is 36,000.
- Plants move with the ground up as well as down (`clean_ground.forest_changes`).
- A ground corner carries the ground for 1.5 m round it: raised for an edge it came through the paving beside. What was raised is pressed back under
  every paving there (`at_edges`).
- A brown patch over a road in render3d was only its coarse far terrain (docs/lezioni/render_e_verifica.md): lower it by 25 m before judging a view.
