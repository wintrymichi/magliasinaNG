# Vegetation

Undergrowth, forest floor, GroundCover, far-tree imposters.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Far trees and imposters

- BeamNG 0.40 draws a forest shape's imposters as opaque squares (white or dark grey, from one far tree in ten to the
  whole slope, for the rest of the session) when it bakes them itself during the session: shape newer than its cached
  imposter (every new build) or an empty cache. In v3.0 and the first nightlies (2026-10-20). The baked files are
  byte-identical to good ones: only the in-session bake and hot reload break. The game's own trees ship
  `<shape>.dae.imposter.dds`, `.imposter_normals.dds` and `.dae.asset.json` and are never baked; far_trees.prebaked
  does the same from dati/far_imposters (baked by the game, md5 of the DAE in baked.json): no bake, no squares.
  A test with a warm cache shows nothing wrong: delete `temp/levels/<level>/art/shapes/trees/far_*` first.
  The imposters fit only the DAE they were baked from: when a far model changes, far_trees prints "no imposter of ..."
  and check_level `far_models_without_imposters` goes over 0. Then bake them again in the game (empty cache, load,
  copy the two DDS of each model from temp) into dati/far_imposters and update the md5 in baked.json.
  Nightly #2 was patched in place (nightly_patch.yml), not built with them: the nightlies from #3 carry them from the build.
  dati/far_imposters is the first folder in dati: prepare_work.py shutil.copy'd every entry of dati and a fresh build
  failed at its first step (IsADirectoryError, found by "Tetti fluttuanti"). It now skips folders; far_trees reads
  them from dati itself. A new folder in dati needs the same: check that prepare_work and package skip or read it.

## Undergrowth (understory, groundcover)

- ECA's `lush_ferns_*` (art/shapes/groundcover) use the material `forest_vegetation`, which East Coast USA itself
  does not define (Cliff and driver_training do): a material lookup in the model's own level found nothing. The
  definitions of the undergrowth models are in dati/understory_materials.json (taken from the game, 2026-10-22).
- An edge band measured from "any other layer" made the whole wood outside the area a light-green speckle: the land
  cover leaves specks of meadow inside the forest. Openings under 400 m2 are no edge (SPECK_M2).
- The trees' crown radius from the model's bounding box (asset_bounds) is wider than the leaves (median 7.3 m): with
  it no forest floor was ever in a gap (0.03 %). The gap test uses the distance to the nearest trunk instead.
- A GroundCover places shapes upright on the ground, not along the slope: a 10 m fallen tree on a 30 deg slope hangs
  5 m in the air. The first limits (9 and 14 deg) still lifted an end 0.7-0.8 m (supervisor review): 4 deg for
  tree_beech_dead_b, 6 deg for _a.
- A GroundCover takes at most 8 Types (Torque3D MAX_COVERTYPES; every GroundCover of the game's levels has at most 8).
  The first version had 16, 34 and 18 in one object each: if the cap holds only the first 8 (all shade rows) would
  have stayed and the light zone would have had nothing (supervisor review, 2026-10-22). Now one GroundCover per
  layer, at most 8 Types each, which also stops one layer's types thinning another's (groundcover.density).
- GroundCover plants have no collision: stumps and 1.5 m stones near a road are drive-through ghosts. Keep them in the
  shade; in the light only small stones, and every model's reach checked against its box (check_light_reach).
- A finishing step can only be tried on a released level after undoing what the step itself added: the released
  .ter already has the verge twins and understory_step refuses it. Map the Verge layers back and drop their names
  from the .ter tail, terrain.json and terrain materials (done for the v3.1 test, 85 s for the step).

## Forest floor (understory, forest_mosaic)

- `understory.face_cells` over the terrain skin (`level_objects/terrain_skin`, 3.9 GB of DAE, ~20 M triangles) ran more
  than 30 min without finishing in the cloud; the SOLID groups alone take about 2 min. The skin's triangles are about a
  terrain square: rasterise its vertices (forest_mosaic.skin_cells, 23 s).
- understory.py imports trees.py, which needs scikit-image: a patch workflow that imports understory must install it.
- The shade rows of the undergrowth hold 10 m fallen beeches and 4 m clumps: understory kept the shade EDGE_M (10 m)
  from every edge. Narrowing the edge to 3 m along roads under the crowns (forest_mosaic) first put the shade 3 m from
  the asphalt; within SHADE_CLEAR_M of a solid mesh there is now only light (reach-checked models) or bare litter.
- A steep bank (Bank layer, >40 deg) is not an opening of the wood: counted as one, the cut slopes made every road in
  the wood look like a meadow edge (wide light bands). Thresholding one smooth noise field gives round blobs with
  smooth outlines: add a finer octave (forest_mosaic._field).
- The terrain skin is not in understory.SOLID, so the undergrowth (and at first the mosaic's woodland grass and outcrop
  stones of 2 m) stood on the forest layers under the skin of the road shoulders, through it beside the asphalt; the
  integrator saw it in a render of this thread (2026-10-23). The skin is ground of its own: no forest layer under it or
  within two squares (forest_mosaic: the verge twins there), outcrops ROCK_CLEAR_M and bank stones BANK_CLEAR squares
  from it and every solid. Check every new GroundCover against the road AND the skin footprint in a render.
- "No grass in the wood" (michi, 2026-10-25, v3.1.1): v3.1 had grass only on the light twins; the shade had none, and
  the verge twins were both "near a mesh" and the mosaic's bare litter, so 75 % of the wood floor 5-10 m from an AI
  road and 50 % at 25-40 m had no plant at all. Measure the layer shares by distance to the AI roads (what the car
  sees) before tuning a cover's density. Now the litter twins (forest_mosaic.LITTER, +2 terrain layers) take the
  bare litter more than two squares from any mesh or skin, and SHADE_GRASS/LITTER_GRASS put grass there; finish step
  forest_grass does it on a level of v3.1. The ground right beside most woodland roads is the terrain skin (a mesh):
  no GroundCover can green it, only its own bushes. The first density (1 tuft per m2 in the shade) looked bare in
  the renders: 2 now. The renders draw each billboard as a 6-blade tuft, thinner than the game's textures: judge the
  density in the game.

## Trees in the houses (2026-12-28, step trees_off_houses)

- michi: trees "sulle case direttamente" at Chiasso and Lugano. Trunks under a roof on the finished levels: 186 at Chiasso (ti_2_m3), 588 in
  ti_1_0, about 170 in the Malcantone v3.6.3 (ferns and hedges apart).
- Not the cause: the measured trees (trees.py). On the kept work data of ti_1_0 none of its 384,261 trees stands in a building of the cadastre or of
  swissBUILDINGS3D. 96 % of the wrong ones were not at a measured place: a later step had MOVED them.
- Cause: clearance.clear_network and canopy._fix move a tree up to 3 m away from a road. clear_network does not look at houses. canopy.blocked looked for
  solid faces between the foot and 4 m up within 0.3 m of the trunk: inside a house, away from the walls, it finds none, so the place counted as free.
  canopy.check had the same blind spot and reported no fault. Now a roof or floor of a building over the trunk blocks the place (canopy.indoors).
- Second cause: forest_fill plants WorldCover woods outside the survey (the rim of a zone) without looking at houses: about 40 far trees a zone.
- Third: the models are wider than the crown measured beside a wall: about 1,300 crowns over 1.5 m into a house in ti_1_0.
- Step `trees_off_houses` puts the finished level right (both maps, 10-60 s): ti_2_m3 207 trees out, 143 narrower or smaller; ti_1_0 871 and 1,711;
  Malcantone 158 and 479. The first version kept every tree lower than the roof: crowns still came out through the walls, so now only trees up to
  3.5 m may stand under a roof. Grass under the houses stays (nobody sees it).
- canopy.blocked: a point on a corner of the 0.5 m raster has no cell centre within 0.3 m, the raster test alone lets it through (found by the test).
- Malcantone, yellow shop building at Magliaso (1688, -732): a row of 14 fan palms on its low roof looked planted in pots, so the step seemed wrong to
  take them. It is not: the "pots" are the skylights of edifici_mcd, the palms had their feet on the ground 3.7 m under the solid roof. Compare the
  foot of a tree with the ground and the roof before judging a render.

## One kind of tree (2026-12-29, step `one_tree`; michi: "un solo tipo di albero con lod")

- The far trees (`far_broad_*`, `far_narrow_*`, `far_fir_*`: our own drawn models) become items of the game's tree models, one for one, same place and
  height, as types `far_<model>` with `collidable` false. Malcantone nightly v3.7: 584,331 trees, 7 s; ti_0_0: 579,144, 7 s. Total items unchanged.
- **Not measured in the game.** The triangles and the detail sizes of the game's trees are only in the game's files. What is known: within 300 m of a
  tree by a road the Malcantone now has twice the game's trees (median 867 -> 1,808), and up to v2.2 woods that dense within 150 m of
  the roads made the hairpins slow (CHANGELOG v2.3). If the nightly is slow in the woods, take `one_tree` out of the Malcantone's swap line first.
- First choice of models was wrong for 8,202 low firs and small trees: "wider than the tree" weighed less than "outside the scale range", so firs of
  8-10 m got the broad `tree_douglasfir_small_b`, up to 2.7 m wider under 4 m of height. Now a narrower model a little out of range wins.
- To check in the game: that `"collidable": false` in managedItemData.json is read (the streamer sets the same field by Lua, which works). If it is not, the Malcantone
  loads half a million trunks more into its collision: a longer load and trees one can hit far from the roads.
- `canopy.check` cannot read a finished level (.cdae: UnicodeDecodeError); it is for the build. For a finished level compare the crowns' reach instead.
- A new item type needs: `canopy.model_sizes` (else trees_off_houses skips it silently), `fartrees.Types` and `zones/ticino_plan.json`.

## Hedges that jump on a step of the ground (2027-01-02)

Tile 39_19 (Viganello): one plant of a hedge stood at the top of a 5 m bank, the next at its foot, because the row runs along the edge of the step and each plant took the ground under itself.
`clean_ground.hedges_up` moves such a row uphill as one and drops plants that then stand double: 14 jumps over 1.2 m among 94 pairs before, 0 of 89 after (8 plants moved, 7 of them dropped). Rare elsewhere
(2 of 246 in central Lugano).
