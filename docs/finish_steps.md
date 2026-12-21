# The finish steps (build_level.FINISH)

What every step of `build_level.FINISH` reads and writes, whether it may run twice on one level, and which steps it must
follow. The same facts, in code, are `finish_guard.STEPS` (beamng/pipeline/finish_guard.py); a pytest checks that this
table and `STEPS` agree (tests/test_finish_guard.py). Made 2026-12-21 from the code of main (47 steps) and the lessons in
docs/lezioni.

## How the guard works

- **Record.** Every level has `levels/<name>/finish_steps.json`, so it goes into the zip as well. `build_level.py`
  starts it when the stages write a new level. `finish()` adds a `started` line before each step and a `done` line
  after it (with `forced` when `--force` let it run). A step that failed stays `started`.
- **Not idempotent = runs once.** `build_level.py --finish <step>` refuses a step whose *Idempotent* is `no` when the
  record has it (`done`, or `started`: the level may be half-changed), and when the level has no record at all (a
  level built before 2026-12-21, a released zip): nothing says whether it has the step already. It refuses before
  any step runs. `--force` runs it anyway: use it only when you know the level does not have the step (or you want
  it twice). Steps marked `yes` always run.
- **Order.** `check_order` fails when FINISH puts a step before one listed in its *After* column, when a step has no
  entry in `STEPS`, or when it is in FINISH twice. `build_level.py` runs it before the first stage, so a wrong order
  stops a build at once (not after 3.5 h of stages). `*` means "after every step that does not have `*` itself".
- **Unknown names.** `--finish typo` used to skip the misspelt step without a word; now it stops with an error.
- **Not covered.** `nightly_patch.yml` calls `MOD.FN` directly, not through `finish()`: it neither checks nor writes
  the record (see "Open points").
- The steps themselves are unchanged: the record is written by `finish()` between the steps; every step copies the
  files it does not know through `bng.LevelWriter`, and `finish()` writes the record again after each step anyway.

*Idempotent* is `yes` only where the code shows that a second run gives the same level (it rebuilds its own files and
drops the ones of an earlier run, or finds nothing left to do), or a run twice in the cloud showed it (see
"Checks"). Everything not shown is `no`, also when the step would probably be fine: a refusal costs one `--force`,
a step applied twice costs a release (road_seams 2026-10-25: stacked ramps up to 78 cm).

## The table

Paths are inside `levels/magliaso_pura/`; `MG/` = `main/MissionGroup/`. "Self-guard" = the step itself stops with
SystemExit when it finds its own group in the level.

| Step | Module.function | Reads | Writes | Idempotent | After | Why / source |
|---|---|---|---|---|---|---|
| `optimize` | optimize_level.level_step | every file of the level | the pipeline shapes merged into fewer tiles, far detail culled; the rest copied | no | | Rewrites every shape (merge, cull); a second pass on merged tiles not shown. Runs first in a build only. |
| `bare_concrete` | bare_concrete.bare_concrete_step | theTerrain.ter, the solid meshes | theTerrain.ter (layers): bare Concrete -> nearest other layer | yes | | A second run finds no bare Concrete left (no change written). |
| `grass` | groundcover.grass_step | MG/level_objects/vegetation/items.level.json | the GroundCover objects (old ones dropped), art/shapes/groundcover/main.materials.json, gc_atlas removed, README.md | yes | | Drops every GroundCover and writes them again. |
| `unpaved` | network_mesh.unpaved_step | theTerrain.ter, MG/roads/surfaces shapes | theTerrain.ter (raised), the unpaved faces' outer edges lowered by up to EDGE_DROP | no | | Lowers edges from where they are: a second run lowers them again. |
| `markings` | markings_rules.markings_rules_step | roads, MG/roads/markings, MG/AIRoads | art/shapes/roads/markings_net_*.dae (old net/v2 paint dropped), art/road/paint.materials.json, signals.json, signalControllerDefinitions.json, MG/AIRoads (give-way drivability) | yes | | Drops its own and the older paint meshes and draws them again. |
| `road_wear` | road_wear.road_wear_step | MG/roads/surfaces, sidewalks, markings, AIRoads | art/shapes/roads/road_wear_*.dae (old dropped), wear textures, roads/main.materials.json, MG/roads/markings items | yes | | Drops its own tiles and objects (SHAPE) and makes them again. |
| `yard_wear` | yard_wear.yard_wear_step | MG/roads/surfaces, markings | art/shapes/roads/yard_wear_*.dae (old dropped), MG/roads/markings items | yes | road_wear | Docstring: "finish step after road_wear" (its layers). |
| `islands` | islands.islands_step | MG/roads/surfaces, roads, islands, AIRoads | islands_*.dae, island textures, MG/roads/islands, road shapes (faces raised), MG/AIRoads (lanes round the islands) | no | markings, road_wear | Docstring: after the road paint and wear, before the steps that place objects. Handles "islands already there" but also splits the AI roads: second run not shown. |
| `far_trees` | far_trees.far_trees_step | forest/*.forest4.json, work trees.npz | forest/far_*.forest4.json, art/shapes/trees/far_* + imposters, art/forest/managedItemData.json | yes | | Drops every far_ file and managed item and makes them again. |
| `signs` | signs_net.signs_step | MG/props/osm, art/shapes/signs, props shapes | art/shapes/props/props_signs.dae, sign textures (resized), bare poles and panorama plates removed, plate triangles turned | no | | Removes and turns things in shapes it did not make; second run not shown. |
| `paved_edges` | network_mesh.paved_edges_step | theTerrain.ter, road shapes | as `unpaved`, for the paved materials, with keep-out cells | no | unpaved | Calls unpaved_step (edges lowered again on a second run). |
| `wall_fill` | walls.wall_fill_step | theTerrain.ter, MG/walls, terrain items | theTerrain.ter (grass layer under the walls), art/shapes/walls/backfill*, README.md | no | | Heights unchanged by design; second run not shown. |
| `wall_doubles` | walls.double_faces_step | every wall and road shape | the wall shapes without the faces drawn twice | no | wall_fill | walls.py: "after wall_fill". Removes faces; second run not shown. |
| `wall_feet` | walls.wall_feet_step | theTerrain.ter, wall shapes | wall shapes (foot vertices lowered) | no | | Docstring: a foot goes down only "where it is not already that deep", but a run twice on v3.1.1 rewrote 342 wall shapes again: 20 values of a shape moved by 0.1 mm more at each run (orig -> run 1 -> run 2: 0.1, then 0.2 mm). Harmless to the eye, not a fixed point. |
| `wall_gaps` | walls.wall_gaps_step | theTerrain.ter, wall shapes | wall shapes (lids over the gaps between tops) | no | wall_feet | walls.py: "after wall_feet". Adds triangles; whether the lids close the gaps for a second run is not shown. |
| `understory` | understory.understory_step | theTerrain.ter, terrain json, materials | theTerrain.ter (verge layers), theTerrain.terrain.json, art/terrains/main.materials.json, darker floor textures, GroundCovers | no | | Self-guard: "the zip has the forest verge layers already". |
| `lamps` | lamps.lamps_step | MG/props/street_lights, AIRoads, terrain, dati/lamps.json, work poses | MG/props/street_lights (old lamps kept, new ones added, lights), README.md | no | islands | Adds lamps to the old ones; FINISH comment "then what stands on it". |
| `roadside` | poles.roadside_step | AIRoads, terrain, street_lights, roads/surfaces | art/shapes/props/roadside_*, MG/props/delineators + country_poles (whole files), props group list | yes | lamps, islands | poles.py: "lamps.lamps_step runs before" (no cable through a lamp). Rewrites both groups whole. |
| `catenary` | railway.catenary_step | MG/railway, roads/surfaces | art/shapes/railway/catenary_*, catenary.materials.json, MG/railway (items appended) | no | | Appends its masts and wires to the railway group: a second run doubles them. |
| `signs_more` | signs_more.signs_more_step | MG/props/osm, the plates of `signs` | props_signs_v28.dae, sign textures, MG/props/osm | no | signs, islands | Self-guard: "the v2.8 signs are placed once". Reads the plates of signs_net. |
| `direction_signs` | direction_signs.direction_signs_step | roads/surfaces, islands, props | art/shapes/signs/dir/* (old dropped), MG/props/direction_signs | yes | islands, signs | Docstring: "after the islands and the signs". Drops its folder and makes it again. |
| `lake` | water.lake_step | props, lake data | art/shapes/lake/*, MG/props/lake | no | | Self-guard: "the v2.8 lake is placed once". |
| `house_details` | buildings_mesh.house_details_step | building shapes, terrain, gwr | art/shapes/buildings/details/*, MG/buildings/details | no | | Self-guard: "house details are placed once". |
| `edifici_veri` | edifici_veri.edifici_veri_step | building shapes, details, extras | art/shapes/buildings/veri/*, MG/buildings/veri, facade triangles dropped from building shapes | no | house_details | Self-guard: "edifici_veri runs once". Docstring: after house_details, before house_extras. |
| `house_extras` | house_extras.house_extras_step | building shapes (roofs, windows) | art/shapes/buildings/extras/* (old dropped), MG/buildings/extras | yes | edifici_veri | Drops its own tiles and group and makes them again; dresses the windows of edifici_veri. |
| `roof_details` | roof_details.roof_details_step | building shapes | building shapes (rims and ridge caps added) | no | house_details, house_extras | Docstring: after house_details and house_extras. Only adds triangles, no check for earlier ones: a second run adds them again. |
| `fuel_stations` | fuel_stations.fuel_stations_step | building shapes, roads, props | art/shapes/props/fuel_* (old dropped), MG/props/fuel, survey canopies dropped from building shapes | no | | Drops triangles from building shapes it did not make; second run not shown. |
| `roof_posts` | roof_posts.roof_posts_step | building shapes, fuel meshes | building shapes (posts added) | yes | roof_details, fuel_stations | Docstring: after roof_details and fuel_stations, before parking, street_life, shopfronts. Skips a roof "on posts already (... a build that ran this step)". |
| `street_life` | street_life.street_life_step | roads, buildings, gwr | art/shapes/props/street_life_poles_* (old dropped), MG/props/street_life, street_life.materials.json | yes | roof_posts | Rewrites its group and tiles whole. roof_posts docstring: before street_life. |
| `shopfronts` | shopfronts.shopfronts_step | buildings, roofs, roads, places | art/shapes/props/shopfronts/* (old folder dropped), MG/props/shopfronts | yes | street_life, roof_posts | Docstring: "after street_life". Drops its folder and makes it again. |
| `parking` | parking.parking_step | MG/AIRoads, markings, ground | city.sites.json parking spots (zones/locations kept), art/shapes/roads/parking_paint_* | yes | roof_posts | Rewrites its spots and paint; roof_posts docstring: before parking. |
| `bus_shelters` | bus_shelters.bus_shelters_step | AIRoads, roads/surfaces, sites | MG/props/bus_shelters (whole file), props group list | yes | islands | Rewrites its group whole. Places objects: after the islands (islands docstring). |
| `stop_paint` | stop_paint.stop_paint_step | dati/stop_paint.json.gz, roads/surfaces, markings | art/shapes/roads/stop_paint.dae (old dropped), MG/roads/markings | yes | markings | Leaves its own shape out when it looks for paint already there. Docstring: before sidewalks. |
| `sidewalks` | sidewalks.sidewalks_step | roads/surfaces, islands, forest, props | art/shapes/roads/sidewalks_*, MG/roads/sidewalks, road shapes (pavement faces out), objects on the pavements lifted | no | stop_paint, roadside, direction_signs | Lesson (strade_e_cordoli.md): "not idempotent: on a zip that already has roads/sidewalks it finds no pavement". Docstring: after the steps that place what stands on the pavements. |
| `roundabouts` | roundabouts.roundabouts_step | roads/surfaces, islands, forest, props | art/shapes/roads/roundabouts.dae, MG/roads/roundabouts, island and road faces removed, objects raised | no | islands, sidewalks | Docstring: "after islands and sidewalks". Raises objects from where they are. |
| `road_seams` | road_seams.road_seams_step | road shapes, MG/roads/markings, islands, sidewalks, roundabouts | road and overlay shapes (vertex heights only) | no | markings, road_wear, yard_wear, islands, sidewalks, roundabouts | Lesson (build_e_release.md): a second run stacks ramps up to 78 cm. Lifts the paint, wear, islands, pavements and roundabouts on a raised face, so it follows them. |
| `steep_skin` | steep_skin.steep_skin_step | theTerrain.ter, roads, walls, buildings, forest | art/shapes/terrain_skin/skin_*, terrain_skin.materials.json, theTerrain.ter (lowered under the skin), skin bushes | no | | Lesson (scarpate_steep_skin.md, terreno.md): a rerun on a released level lowers the terrain under the old skin a second time. |
| `steep_yards` | steep_skin.steep_yards_step | road shapes, theTerrain.ter | road shapes (steep yard faces -> YARD_MAT), roads/main.materials.json | no | steep_skin | Docstring: after steep_skin (its bank texture). Second run not shown. |
| `skin_grass` | steep_skin.skin_grass_step | skin shapes, theTerrain.ter, forest | skin shapes (meadow banks removed), theTerrain.ter (meadow layer), skin bushes removed | no | steep_skin | Lesson (scarpate_steep_skin.md): "not idempotent (a second run took another 0.4 %): run it once on a zip". |
| `skin_blend` | steep_skin.skin_blend_step | skin and road shapes, skin materials | skin textures and vertex colours, t_hard_bank_* | yes | skin_grass | Docstring: "nothing to do on a level that has the fringe already". |
| `forest_mosaic` | forest_mosaic.forest_mosaic_step | theTerrain.ter, terrain json, trees | theTerrain.ter (mosaic twins of the floor layers), theTerrain.terrain.json, terrain materials, GroundCovers | no | understory | Docstring: "after understory.understory_step". Adds twin layers; second run not shown. |
| `forest_grass` | forest_mosaic.grass_step | theTerrain.terrain.json, theTerrain.ter | GroundCovers, groundcover materials, litter twins on a v3.1 level | yes | forest_mosaic | Docstring: "In a full build after forest_mosaic it writes the same objects (no change)". |
| `vineyards_ground` | vineyards.ground_step | vineyard shapes, theTerrain.ter, work/terrain_heights.npy | vineyard shapes (vertices moved by the terrain change) | no | unpaved, paved_edges, steep_skin | Docstring: after every step that changes the terrain. Moves vertices by the change since stage_terrain: a second run moves them again. |
| `ambient_sounds` | ambient_sounds.ambient_sounds_step | WaterBlock, AIRoads, theTerrain.ter, OSM | MG/ambient sounds group (old dropped), MG items | yes | | Drops its group and writes it again. |
| `races` | races.races_step | MG/AIRoads, spawn points | gameplay/missions/*/race files | yes | markings, islands | Follows the AI roads as written (markings and islands change MG/AIRoads); rewrites the missions. |
| `same_textures` | same_textures.same_textures_step | every texture, json, dae, cs, lua | duplicate textures removed, references pointed at the first copy | yes | * | Fixed point: a second run finds no copies. After every step that writes textures. |
| `game_paths` | game_paths.game_paths_step | every json, dati/game_paths_0.40.json | json strings naming moved game files | yes | *, same_textures | Docstring: "this last finishing step". A second run finds no old paths. |

## Checks (2026-12-21)

No build, no workflow. Base: the v3.1.1 release zip (the last one main's steps can read: v3.4 ships compiled
.cdae shapes), unpacked once; every run on its own `cp -al` copy (`MAGLIASO_LEVEL_DIR` pointing at it), with
`MAGLIASO_OSM_PINNED=1` and an empty `MAGLIASO_ROOT`. Hashes: sha256 of every file under `levels/`, without
`finish_steps.json`. `bng.pid()` is `uuid4`, so files with a persistentId differ between any two runs of the same
code: they are compared with the uuids masked.

**With and without the guard** (main at d30563c vs this branch, `--force` on the copy without a record), 18 steps:
game_paths, same_textures, races, ambient_sounds, bare_concrete, grass, stop_paint, bus_shelters, roof_posts,
forest_grass, wall_feet, skin_blend, direction_signs, house_extras, street_life, roof_details, lamps, catenary.
All 18: the same files, byte for byte, but the uuids (0 to 3 files per step, e.g. MG/props/bus_shelters/items.level.json).
The new code adds only `levels/magliaso_pura/finish_steps.json`. Not run in the cloud: `parking` (over 25 min, stopped),
`far_trees` (needs work/trees.npz), and the steps that need build data or take hours (optimize, unpaved, paved_edges,
steep_skin, the wall and road steps).

**Run twice on one copy** (new code; the second run without `--force`):

| Step | Second run vs first |
|---|---|
| game_paths, races, same_textures, bare_concrete, forest_grass, skin_blend, roof_posts | identical |
| grass, ambient_sounds, stop_paint, direction_signs | identical but the uuids |
| wall_feet | 342 wall shapes rewritten: 20 values per shape 0.1 mm further at each run -> `no` |
| catenary (second run with `--force`) | the railway group grew again: 43 lines naming the catenary in MG/railway/items.level.json of v3.1.1, 86 after one run, 129 after two (masts and wires placed again) -> `no` (the guard refuses the second run without `--force`) |

**Refusals** (the copy without a record): `--finish skin_grass road_seams` stops before running anything (exit 1, both
named); `--finish skin_gras` stops with "no finish step skin_gras"; after `catenary` ran, `--finish catenary races`
stops with "catenary: not idempotent and the level has it already".

## Open points

- `nightly_patch.yml` runs `MOD.FN` without `finish()`: the patched zip has no line for the step in its record. To
  get the guard there too, run `python build_level.py --finish $STEP` with `MAGLIASO_LEVEL_DIR=$L/levels/magliaso_pura`
  (needs michi's ok: it changes a workflow).
- The v3.4 code (branch of the v3.4 tag, 111 steps) is not on main. When it is merged, every new step needs an
  entry in `finish_guard.STEPS` and a row here, or `build_level.py` stops at once (that is the point of the check).
- Rows with `no` and "second run not shown" can become `yes` after a run twice on a copy (`cp -al`) with equal hashes.
