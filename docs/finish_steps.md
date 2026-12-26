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
- **Hand-made steps on a finished level.** Not with `--finish` (they read Collada, a finished level is compiled): `swap_buildings.py` runs
  them there and marks them `done` in the record with a note.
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
| `motorway` | motorway.motorway_step | OSM motorways and ramps, roads/surfaces, the terrain | art/shapes/signs/motorway/*, MG/props/motorway | yes | direction_signs | Ticino zones only. Exit boards, gantries, gores, limits, motorway start and no entry signs, delineators, SOS posts. Drops its folder and makes it again. |
| `sidewalks` | sidewalks.sidewalks_step | roads/surfaces, islands, forest, props | art/shapes/roads/sidewalks_*, MG/roads/sidewalks, road shapes (pavement faces out), objects on the pavements lifted | no | stop_paint, roadside, direction_signs | Lesson (strade_e_cordoli.md): "not idempotent: on a zip that already has roads/sidewalks it finds no pavement". Docstring: after the steps that place what stands on the pavements. |
| `roundabouts` | roundabouts.roundabouts_step | roads/surfaces, islands, forest, props | art/shapes/roads/roundabouts.dae, MG/roads/roundabouts, island and road faces removed, objects raised | no | islands, sidewalks | Docstring: "after islands and sidewalks". Raises objects from where they are. |
| `road_seams` | road_seams.road_seams_step | road shapes, MG/roads/markings, islands, sidewalks, roundabouts | road and overlay shapes (vertex heights only) | no | markings, road_wear, yard_wear, islands, sidewalks, roundabouts | Lesson (build_e_release.md): a second run stacks ramps up to 78 cm. Lifts the paint, wear, islands, pavements and roundabouts on a raised face, so it follows them. |
| `road_humps` | road_humps.road_humps_step | road shapes, theTerrain.ter | road shapes, far copies and collision (heights), theTerrain.ter (lowered under faces that went down) | no | road_seams | Single vertices out of the plane of the road go back to it; the steps between two pieces of road (up to 0.7 m) close and the rows of teeth where two slopes meet become smooth (road_steps.py). A second run would look again at what the first one left: not shown to change nothing. |
| `pavements` | pavements.pavements_step | MG/roads/sidewalks, road and wall shapes, theTerrain.ter | the same shapes (heights), what stands on the pavements, theTerrain.ter | no | sidewalks, road_seams, road_humps | Every pavement at the height of its road plus the kerb, its picture laid on again where a ramp became level or upright. A second run moves some 60 vertices more by a few centimetres (harmless, but not the same files). |
| `edge_bites` | edge_bites.edge_bites_step | road shapes, sidewalk, wall, building shapes, theTerrain.ter | road shapes and their collision (faces added) | no | road_seams, road_humps, pavements | Notches, slits and steps in the outline of the carriageways filled with the road's own material. A second run finds a few more small ones in the new outline. |
| `wall_tops` | wall_tops.wall_tops_step | MG/walls (rwalls_*), roadside_walls.json, fences on them | the same shapes (heights) | yes | pavements | Straight tops for the roadside walls; nothing to do where they are straight (walls.roadside_runs makes them so in a new build). |
| `straight_lines` | straight_lines.straight_lines_step | MG/roads/markings (markings_net_*), MG/AIRoads, road shapes | markings_net_* and their rows | no | markings, road_seams, road_humps, pavements, edge_bites | The painted lines along the roads laid again as smooth curves; stop lines, crossings, arrows and texts stay. A second run is harmless (the lines go where they are, 0.02 % more or less of them) but the files are not the same. |
| `steep_skin` | steep_skin.steep_skin_step | theTerrain.ter, roads, walls, buildings, forest | art/shapes/terrain_skin/skin_*, terrain_skin.materials.json, theTerrain.ter (lowered under the skin), skin bushes | no | | Lesson (scarpate_steep_skin.md, terreno.md): a rerun on a released level lowers the terrain under the old skin a second time. |
| `steep_yards` | steep_skin.steep_yards_step | road shapes, theTerrain.ter | road shapes (steep yard faces -> YARD_MAT), roads/main.materials.json | no | steep_skin | Docstring: after steep_skin (its bank texture). Second run not shown. |
| `skin_grass` | steep_skin.skin_grass_step | skin shapes, theTerrain.ter, forest | skin shapes (meadow banks removed), theTerrain.ter (meadow layer), skin bushes removed | no | steep_skin | Lesson (scarpate_steep_skin.md): "not idempotent (a second run took another 0.4 %): run it once on a zip". |
| `skin_blend` | steep_skin.skin_blend_step | skin and road shapes, skin materials | skin textures and vertex colours, t_hard_bank_* | yes | skin_grass | Docstring: "nothing to do on a level that has the fringe already". |
| `forest_mosaic` | forest_mosaic.forest_mosaic_step | theTerrain.ter, terrain json, trees | theTerrain.ter (mosaic twins of the floor layers), theTerrain.terrain.json, terrain materials, GroundCovers | no | understory | Docstring: "after understory.understory_step". Adds twin layers; second run not shown. |
| `forest_grass` | forest_mosaic.grass_step | theTerrain.terrain.json, theTerrain.ter | GroundCovers, groundcover materials, litter twins on a v3.1 level | yes | forest_mosaic | Docstring: "In a full build after forest_mosaic it writes the same objects (no change)". |
| `vineyards_ground` | vineyards.ground_step | vineyard shapes, theTerrain.ter, work/terrain_heights.npy | vineyard shapes (vertices moved by the terrain change) | no | unpaved, paved_edges, steep_skin | Docstring: after every step that changes the terrain. Moves vertices by the change since stage_terrain: a second run moves them again. |
| `one_ground` | one_ground.one_ground_step | terrain skin, steep yard faces, road, wall, building shapes, theTerrain.ter, forest | theTerrain.ter (heights and layers), forest items (heights), road shapes (steep yard faces out); art/shapes/terrain_skin/* and MG/level_objects/terrain_skin removed | yes | steep_skin, steep_yards, skin_grass, skin_blend, skin_rock, terrain_spikes, forest_mosaic, vineyards_ground, vanilla_plants, rock_faces, via_golf, road_humps, pavements, edge_bites, wall_tops | Docstring: after everything that is placed on the ground, before lod. Without a skin it does nothing. |
| `bank_ground` | bank_ground.bank_ground_step | theTerrain.ter, road, wall, building shapes, terrain materials | theTerrain.ter (layers, eight more), theTerrain.terrain.json, art/terrains/main.materials.json, art/terrains/t_bank_fall*_{b,nm}.png | yes | season, one_ground, forest_mosaic, edge_blend | Eight layers for the steep banks, one for each direction they fall. A second run does nothing: the level has the layers. At most 32 go into the game's terrain shader: it does nothing where eight more do not fit. |
| `ground_colours` | ground_colours.ground_colours_step | t_base_natural_b.png (edge_blend), theTerrain.ter (layers), terrain materials | art/terrains/t_base_{grass,forest,bank,...}_b.png, art/terrains/main.materials.json | yes | season, one_ground, bank_ground, edge_blend | Always starts from the shared map and the layers. |
| `ambient_sounds` | ambient_sounds.ambient_sounds_step | WaterBlock, AIRoads, theTerrain.ter, OSM | MG/ambient sounds group (old dropped), MG items | yes | | Drops its group and writes it again. |
| `races` | races.races_step | MG/AIRoads, spawn points | gameplay/missions/*/race files | yes | markings, islands | Follows the AI roads as written (markings and islands change MG/AIRoads); rewrites the missions. |
| `same_textures` | same_textures.same_textures_step | every texture, json, dae, cs, lua | duplicate textures removed, references pointed at the first copy | yes | * | Fixed point: a second run finds no copies. After every step that writes textures. |
| `game_paths` | game_paths.game_paths_step | every json, dati/game_paths_0.40.json | json strings naming moved game files | yes | *, same_textures | Docstring: "this last finishing step". A second run finds no old paths. |
| `bare_paved` | bare_paved.bare_paved_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `wall_teeth` | wall_teeth.wall_teeth_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `wall_textures` | wall_textures.wall_textures_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `facade_relief` | facade_relief.facade_relief_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `tall_posts` | roof_posts.tall_posts_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `skin_rock` | skin_rock.skin_rock_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `terrain_spikes` | terrain_spikes.terrain_spikes_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `season` | season.season_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `ponte_magliaso` | ponte_magliaso.ponte_magliaso_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `photo_details` | photo_details.photo_details_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `da_renato` | da_renato.da_renato_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `negozi_magliaso` | negozi_magliaso.negozi_magliaso_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `distributori_magliaso` | distributori_magliaso.distributori_magliaso_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `fila_renato` | fila_renato.fila_renato_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `edifici_mcd` | edifici_mcd.edifici_mcd_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `pura_cantonale` | pura_cantonale.pura_cantonale_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `stazione_ponte_tresa` | stazione_ponte_tresa.stazione_ponte_tresa_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `tresa_bay` | tresa_bay.tresa_bay_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `lungolago_ponte_tresa` | lungolago_ponte_tresa.lungolago_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `hotel_sole` | hotel_sole.hotel_sole_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `caslano_flp` | caslano_flp.caslano_flp_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `coop_caslano` | coop_caslano.coop_caslano_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `municipio_caslano` | municipio_caslano.municipio_caslano_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `battello` | battello.battello_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `gardenia_caslano` | gardenia_caslano.gardenia_caslano_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `stazioni_flp` | stazioni_flp.stazioni_flp_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `golf_club` | golf_club.golf_club_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `raiffeisen_agno` | raiffeisen_agno.raiffeisen_agno_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `agno_flp` | agno_flp.agno_flp_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `neggio_municipio` | neggio_municipio.neggio_municipio_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `novaggio_centro` | novaggio_centro.novaggio_centro_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `ospedale_malcantonese` | ospedale_malcantonese.ospedale_malcantonese_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `breno` | breno.breno_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `croce_bedigliora` | croce_bedigliora.croce_bedigliora_step | road shapes (heights), AI roads, forest tufts | props/croce_bedigliora, its shape and materials, 3 forest files, AIRoads | yes |  | Run twice on v3.5 (2026-12-24): the second run changes only persistentIds. On a released level it moves the cross from the old spot. Run it after the steps that move the asphalt. |
| `caslano_giro2` | caslano_giro2.caslano_giro2_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `scuole_paladina_agno` | scuole_paladina_agno.scuole_paladina_agno_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `aranno` | aranno.aranno_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `cademario` | cademario.cademario_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `bioggio` | bioggio.bioggio_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `curio_bedigliora` | curio_bedigliora.curio_bedigliora_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `magliasina_caslano` | magliasina_caslano.magliasina_caslano_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `colomba_tornanti` | colomba_tornanti.colomba_tornanti_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `salita_bosco` | salita_bosco.salita_bosco_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `pura_arrivo` | pura_arrivo.pura_arrivo_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `dogana_ponte_tresa` | dogana_ponte_tresa.dogana_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `negozi_ovest` | negozi_ovest.negozi_ovest_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `negozi_d` | negozi_d.negozi_d_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `negozi_novaggio` | negozi_novaggio.negozi_novaggio_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `negozi_c` | negozi_c.negozi_c_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `negozi_caslano` | negozi_caslano.negozi_caslano_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `benzinai` | benzinai.benzinai_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `ristoranti` | ristoranti.ristoranti_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `luoghi` | luoghi.luoghi_step | dati/luoghi_ticino.json, building shapes, the material mp_wall_stone | art/shapes/luoghi/*, MG/buildings/luoghi, the same pieces dropped from the building shapes | no | wall_textures, facade_relief, house_details, house_extras, roof_details | Ticino zones with a place of the file (the castles of Bellinzona: ti_1_3); a no-op elsewhere and always for the Malcantone. Follows the walls out of the polygons (luoghi.follow). Self-guard: "the level has the places already". |
| `lugano` | lugano.lugano_step (lugano_riforma, lugano_lac, lugano_lago) | dati/luoghi_ticino.json (kind lugano), building shapes, terrain, AIRoads | art/shapes/lugano_*/*, MG/props/lugano_*, pieces dropped from the building, shop front and awning shapes, forest/holm_oak and tree_beech_small_d, MG/props/osm/furniture (wooden benches on the quay out) | no (each part refuses when its shape is there) | luoghi, facade_relief, house_details, house_extras, shopfronts, street_life, far_trees | Only the zone ti_1_0; needs opacity_maps after it for the railings, balconies and signs. |
| `lugano_riva` | lugano_riva.riva_step (lugano_vela, lugano_manzoni) | dati/luoghi_ticino.json (kind lugano), building, relief and shop shapes, terrain | art/shapes/lugano_vela/*, art/shapes/lugano_manzoni/*, MG/props/lugano_vela and lugano_manzoni, pieces dropped from the building, relief and shop shapes, forest/tree_* (trees standing in the new fronts out) | no (each part refuses when its shape is there) | lugano, wall_textures, roof_details | Only the zone ti_1_0; before case_auto (its polygons are in luoghi_ticino.json) and opacity_maps. |
| `bellinzona_centro` | bellinzona_centro.centro_step (bellinzona_collegiata, bellinzona_piazza, bellinzona_nosetto, bellinzona_castello) | dati/luoghi_ticino.json (kind bellinzona), building, relief, shop and road shapes, terrain | art/shapes/bellinzona_*/*, MG/props/bellinzona_*, pieces dropped from the building, relief, shop and road shapes (paving of the two squares written again at the same height), forest/* (plants in the new pieces out, one tree in) | no (each part refuses when its shape is there) | lugano_riva, wall_textures, roof_details | Only the zone ti_1_3; before case_auto. Runs on a finished zone too (swap_buildings.py). |
| `locarno_centro` | locarno_centro.centro_step (locarno_castello, locarno_ovest, locarno_nord, locarno_sud) | dati/luoghi_ticino.json (kind locarno), building, relief, shop and road shapes, terrain | art/shapes/locarno_*/*, MG/props/locarno_*, pieces dropped from the building, relief, shop and road shapes (paving and wear of Piazza Grande written again as cobbles at the same height), forest/* (grass, two pots and planters on the square out) | no (each part refuses when its shape is there) | bellinzona_centro, wall_textures, roof_details | Only the zone ti_m1_2; before case_auto. Runs on a finished zone too (swap_buildings.py). |
| `stazioni_ticino` | stazioni_ticino.stazioni_step | dati/stazioni_ticino.json, building / house / shop shapes, props, roads, sidewalks, walls, terrain skin, terrain | art/shapes/stazione_*/*, MG/buildings/stazione_*, the old pieces dropped from those shapes, the small props inside the stations, theTerrain.ter lowered and the old paving, paint and low walls cut under the platforms and ramps (stazioni_sotto.py) | no | wall_textures, facade_relief, house_details, house_extras, roof_details, shopfronts | Ticino zones with one of the five stations (Lugano ti_1_0, Bellinzona ti_1_3, Locarno ti_m1_2, Chiasso ti_2_m3, Mendrisio ti_1_m2); a no-op elsewhere and always for the Malcantone. A zone finished before 2026-12-23: `python stazioni_ticino.py <root> --refit`. |
| `cadenazzo` | cadenazzo.cadenazzo_step (cadenazzo_ovest, _centro, _ponte, _silo, _strada, _kit) | dati/luoghi_ticino.json (kind cadenazzo), building shapes, props, roads, terrain, AIRoads, signals.json | art/shapes/cadenazzo_*/*, MG/props/cadenazzo_*, art/shapes/roads/cadenazzo_deck and _paint, the old pieces cut from the building, prop, island, roundabout and marking shapes, theTerrain.ter under the old island, forest rows, the AI roads of the station junction, semafori_a_mano.json (the lenses traffic_lights lights up) | no (refuses when semafori_a_mano.json is there) | luoghi, facade_relief, house_details, house_extras, shopfronts, street_life, markings, road_wear, islands, roundabouts, sidewalks, signs_more, direction_signs, photo_details, far_trees | Only the zone ti_1_2, a no-op elsewhere. Needs ai_graph and traffic_lights after it, opacity_maps for signs and railings. |
| `trevano` | trevano.trevano_step (trevano_cpt, _centro, _scuola, _kit) | dati/luoghi_ticino.json (kind trevano), building, relief, house and shop shapes, terrain, forest | art/shapes/trevano_*/*, MG/props/trevano_*, the old pieces cut from those shapes, forest rows inside the new buildings and on the setts | no | luoghi, wall_textures, facade_relief, house_details, house_extras, roof_details, shopfronts, islands, sidewalks | Does nothing when the level has it already or outside ti_1_0. Before `case_auto`. |
| `case_auto` | case_auto.case_auto_step | not reviewed | not reviewed | no | luoghi, lugano, lugano_riva, stazioni_ticino, cadenazzo, trevano | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `case_auto` | case_auto.case_auto_step | not reviewed | not reviewed | no | luoghi, lugano, lugano_riva, bellinzona_centro, stazioni_ticino, cadenazzo | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `case_auto` | case_auto.case_auto_step | not reviewed | not reviewed | no | luoghi, lugano, lugano_riva, bellinzona_centro, locarno_centro, stazioni_ticino, cadenazzo | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `catene` | catene.catene_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `cartelloni` | cartelloni.cartelloni_step | dati/billboards_mly.json (a zone: ticino_mly), MG/AIRoads, MG/roads, buildings, walls, props, water, forest/, theTerrain.ter | art/shapes/props/cartelloni/*, MG/props/cartelloni, the props group list | yes | | On a level that has the boards (released ones too: .cdae, streamed tiles) it only moves or drops those that do not stand on free ground (class Around) and writes nothing when all do; run twice on v3.6.1 (2026-12-25): 69 of 74 places corrected, then 0 and no file written. `--check` only lists them. |
| `benzinai_auto` | benzinai_auto.benzinai_auto_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `vanilla_plants` | vanilla_plants.vanilla_plants_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `vanilla_palms` | palms.vanilla_palms_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `tall_hedges` | vanilla_plants.tall_hedges_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `rock_faces` | rock_faces.rock_faces_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `opacity_maps` | opacity_maps.opacity_maps_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `via_golf` | via_golf.via_golf_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `radars` | radars.radars_step | dati/radars.json, radar_law.json; in a Ticino zone also OpenStreetMap's speed cameras (zone_data.radars) | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `pasta_bus` | pasta_bus.pasta_bus_step | beamng/mod/vehicles | vehicles/ beside levels/ (a configuration of the game's citybus) | yes |  | Copies files only; a test runs it twice. |
| `props_off_road` | props_off_road.props_off_road_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `ai_graph` | ai_graph.ai_graph_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `traffic_lights` | traffic_lights.traffic_lights_step | OSM (`dati/osm_area.json.gz`), AIRoads, roads/surfaces, sidewalks, markings, buildings, walls, the terrain, `signals.json` | `signals.json`, `props/traffic_lights`, `roads/markings` + `art/shapes/roads/signal_lines_*.dae` | yes | markings, sidewalks, ai_graph | Takes out every light there is (its own, or the ones older markings wrote) and writes them again; the stop and give-way points of an approach that gets a light go for good, so after `markings` alone run it again. Run twice on a copy of v3.5 and of the zone ti_1_0 (2026-12-22): same signals and heads. |
| `verge_grass` | verge_grass.verge_grass_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `edge_blend` | edge_blend.edge_blend_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `road_lips` | road_lips.road_lips_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `tunnels` | tunnels.tunnels_step | data/tlm (tunnel lines) or beamng/ticino/dati/tunnels_tlm.json.gz, the terrain, skin, walls, fences, roads, AI roads | the tubes, portals and lights, holes in the .ter (layer 255), triangles and forest items in the way taken out, AI roads through the tubes | no | steep_skin, vineyards_ground, edge_blend, road_lips | Ticino zones only (zone_steps.ZONE_ONLY). Before forest_props: the terrain it cuts is the final one. |
| `edge_lips` | edge_lips.edge_lips_step | road shapes, sidewalk, wall, building shapes, theTerrain.ter | road shapes and their collision (faces added) | no | edge_bites, one_ground | A slope at every edge of the asphalt that stands over the ground and has none. After road_lips in a build, after one_ground on a released level: the ground must be final. |
| `forest_props` | forest_props.forest_props_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `lod` | lod.lod_step | not reviewed | not reviewed | no |  | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. |
| `compile_shapes` | compile_shapes.compile_shapes_step | not reviewed | not reviewed | no | *, game_paths | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `roofs_two_sided` | roofs_two_sided.roofs_two_sided_step | not reviewed | not reviewed | no | *, compile_shapes | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `spawn_previews` | spawn_previews.spawn_previews_step | not reviewed | not reviewed | no | *, roofs_two_sided | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_clean` | perf_clean.clean_step | not reviewed | not reviewed | no | *, spawn_previews | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_collision` | perf_collision.collision_step | not reviewed | not reviewed | no | *, perf_clean | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_joints` | perf_joints.joints_step | not reviewed | not reviewed | no | *, perf_collision | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_trim` | perf_trim.trim_step | not reviewed | not reviewed | no | *, perf_joints | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_hidden` | perf_hidden.hidden_step | not reviewed | not reviewed | no | *, perf_trim | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_edges` | perf_edges.edges_step | not reviewed | not reviewed | no | *, perf_hidden | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_models` | perf_models.models_step | not reviewed | not reviewed | no | *, perf_edges | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_distance` | perf_distance.distance_step | not reviewed | not reviewed | no | *, perf_models | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_far` | perf_far.far_step | not reviewed | not reviewed | no | *, perf_distance | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_textures` | perf_textures.textures_step | not reviewed | not reviewed | no | *, perf_far | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_atlas` | perf_atlas.atlas_step | not reviewed | not reviewed | no | *, perf_textures | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_settings` | perf_settings.settings_step | not reviewed | not reviewed | no | *, perf_atlas | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_forest` | perf_forest.forest_step | not reviewed | not reviewed | no | *, perf_settings | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `perf_stream` | perf_stream.stream_step | not reviewed | not reviewed | no | *, perf_forest | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `rails_fix` | rails_fix.rails_fix_step | forest/italy_guardrails_*, road, wall, building shapes (also streamed), AI roads, theTerrain.ter | forest/italy_guardrails_*.forest4.json, forest/prop_* and lights that stood in a rail, art/shapes/guardrails/rails_fix.txt | yes | *, perf_stream, road_humps, pavements, wall_tops, one_ground | Lays every run of guard rails again along the edge of the road, the pieces joined. The marker rails_fix.txt makes a second run do nothing. |
| `race_ground` | race_ground.race_ground_step | dati/missions, gameplay/missions/<level>/timeTrial, road shapes, theTerrain.ter | gameplay/missions/<level>/timeTrial (missing missions, heights of the positions) | yes | *, perf_stream, races, road_humps, pavements, one_ground | A second run on the v3.5 level adds and moves nothing (2026-12-24). |
| `perf_race` | perf_race.race_step | gameplay/missions, AI roads, stream/t_*.json, far shapes | stream/races.json | no | *, perf_stream, race_ground | Came with the v3.5 merge (2026-12-22), not reviewed yet: `no` until a run twice on a copy shows otherwise. Runs on the finished level, after game_paths, in the order of FINISH. |
| `drive_check` | drive_check.drive_check_step | every shape that collides, the terrain, AI roads | drive_check.json in the level folder (a report, nothing else) | yes | tunnels, perf_race | Ticino zones only. Drives every AI road over the finished level: void, step, ground over the road, low, wall, narrow; the worst ones in the log. |
| `zone_names` | zone_names.zone_names_step | every materials.json, the pictures they name, all shapes | the names of the materials and pictures the zone made itself (x -> x__<hash of the content>), in the shapes too | yes | *, perf_race | Ticino zones only: the region merges the zones' materials and pictures by name. A name that ends in a hash stays. |

## Ticino zones (zone_steps.py, 2026-12-22)

One pipeline builds the Malcantone level and the 87 zones of the Ticino level (`MAGLIASO_ZONE`, `config.ZONE`; the same
frame of coordinates). **A new step is generic and runs in every zone unless `beamng/pipeline/zone_steps.py` says
otherwise**, so what is improved in the Malcantone comes to Ticino with the zones' next build. `finish()` asks
`zone_steps.skip(name)` before every step and writes `skipped` with the reason into the record.

| In a zone | Steps |
|---|---|
| only in zones | `motorway`, `tunnels`, `drive_check`, `zone_names` |
| left out (`ZONE_SKIP`) | `races`, `perf_race` (time trials: Malcantone), `spawn_previews` (region_base.py names the spawns), `perf_stream` (the region has its own streamer), `perf_textures`, `perf_atlas` (they make pictures of one level's own, the zones share theirs), `perf_forest` (pair shapes of one level's own plants; the region's forest types are one fixed list) |
| only where the place is (`PLACES`) | the steps made by hand for one place (`ponte_magliaso`, `coop_caslano`, `bioggio`, `ristoranti`...): in the zones whose core touches the place's box + 100 m. A step with places in several villages also filters its own list with `area.here(x, y)` |
| everywhere | all the others, with `MAGLIASO_CDAE=1`: `compile_shapes` and the `perf_*` steps work on the zone's `.cdae`, which the slicer cuts (beamng/ticino/cdae_cut.py) |

**A new step made by hand for one place** needs its box in `zone_steps.PLACES`: without it, it would build that place in
all 87 zones or stop there (`tests/test_zone_steps.py` finds the usual forms of such constants, not all). **A step with
new materials or pictures** needs nothing (`zone_names`). **A step with new forest item types** needs them in the
region's plan: `python beamng/ticino/region_plan.py --level <level folder that has them>` (the lists only grow; a type
that is not in the plan stops the zone's slice).

- A generic step that finds nothing to work on in a sparse zone (empty arrays) is left out, with a `::warning` in the
  log and on the page of the GitHub run, and a note in the record. Read them: a real error can look the same (case_auto
  lost every house of a zone that way).
- A `perf_*` step that stops for any reason is left out as well, and the level is put back as it was before it.
- `--finish --rest` runs the steps the record does not have yet; `--minutes=<n>` starts no step after n minutes and
  prints what is left. zone_finish.yml chains up to six jobs of 95 minutes with them, the first one right after the stages.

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
- The v3.5 code (tag v3.5, 135 steps) was merged into main on 2026-12-22. Its 88 new steps got an entry in
  `finish_guard.STEPS` and a row here, all `no` and "not reviewed": review them one by one (what they read and write,
  a run twice on a copy) and fill in their rows.
- Rows with `no` and "second run not shown" can become `yes` after a run twice on a copy (`cp -al`) with equal hashes.
