# Cut slopes (steep_skin)

The terrain skin on steep banks and cuts: geometry, colours, textures, rock, grass.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## v3.6: the skin is gone (step one_ground, 2026-12-24)

michi, six screenshots of v3.5: "puoi fixxare le scarpate una volta per tutte". Everything below about the skin is history:
the steps still make it in a build, but only as the surface that one_ground then gives to the terrain itself.

- **Every fault of the slopes came from having two grounds.** Pale patches = the end of the skin; the bare strips across the
  banks = the skin stopped 0.7 m short of every border of its 192 m tiles (1.4 m of old terrain, 25 cm lower); sheets of
  rock in the air and black holes = skin_grass took the earth of the skin away and left its rock over ground that had been
  lowered. Ten steps had each repaired one of these on top of the others. When the third repair of a thing is needed, look
  at why the thing is there.
- The terrain alone can carry the slopes: a least squares fit of the game's own triangles (1.5 m) to the ground one saw
  is 4.4 cm off on average (rms) over 5.2 km2, 3 % of it more than 10 cm. The skin cost 0.75 GB to download, 18 million
  triangles and most of the collision.
- The fit works because the vertices under a road count for nothing: they are free, and the bank's plane goes on down
  under the asphalt. The ground meets the road along its edge instead of in steps of the grid.
- What must go with the ground: the forest items that stood on the skin AND those buried in it (the first version moved only
  what stood on top: bushes in the air), the scene group, the entries in stream/t_*.json, index.json and races.json, the far copies and
  the collision twins. The two pictures mp_hard_bank borrows from the skin's folder stay
  (whatever a materials.json outside the folder names).
- mp_hard_bank (steep_yards) was the same mistake in the road shapes: 17 ha of yard faces painted like the skin. In a released
  level (.cdae, three details, far copies, collision, merged materials) faces cannot be taken out everywhere, so their vertices go
  0.6 m under the ground; in a build they are left out.
- Failed: a point-in-triangle search that indexed all bank faces again for every shape ran 15 minutes without an end:
  first cut both sides to their common box (level_shapes.pairs), and keep the result of the long part on disk before trying
  the short one.
- Check with level_shapes.LevelShapes: it lists what the game draws close up on a build and on a released level alike
  (scene rows, stream tiles, far copies apart).

After the first test in the game (31 photos, the same day):

- **Teeth of ground beside roads and along slope tops.** The game splits its squares along alternating diagonals: an edge that runs
  athwart the grid becomes a saw, and the least squares fit made it exact, tooth by tooth. one_ground now limits the twist of
  a square (H00 - H01 - H10 + H11) to 0.4 m softly (SAW, W_SAW) and frees the old teeth near roads. Twist over 1 m within 8 m of
  the drivable roads: 128,556 squares in v3.5, 94,261 with the first rule, 34,748 now. The limit is soft: do not assert it hard in a test.
- The report's error of the fit rose from 5.2 to 12 cm with that and looked like a step back: the freed old teeth count in it. On the
  ground the skin had covered it went from 5.3 to 6.8 cm. Compare a number over the same vertices or not at all.
- **bank_ground, second drawing.** The terrain's texture is projected from above: on a 60 degree bank it is drawn 2 times as long, on
  70 degrees 3 times. It was not thought of when the skin (which had a picture of its own) went. Eight copies of the
  layer (BankFall0-7), each squeezed 2 times along the way its banks fall, put that right.
- **Wrong assumption: "the game's Bank layer looks bad on banks".** It came from my own renderer, which had a stand-in for that
  texture. In the game it is a good mossy ground, only stretched. The first drawing (leaves, neutral colours) would have been a
  step back. Judge a layer of the game on photos of the game, and compare a drawing with it at the photo's true scale (b04:
  the crop is 1.77 x 1.34 m of ground).
- Other faults of that first drawing: leaves too small, the mean too yellow, dark gaps that came out green, banks in the wood given
  grass by "the nearest natural layer", strips of leaves in meadow banks. All seen only side by side with a photo.
- Render the WORST places first. The steepest banks were drawn for the first time after the test zip was built.
- The bites in the edge of the asphalt look like the work of the step, now that the skin no longer lies over them. They were there
  in v3.5: compare before blaming (docs/problemi_noti.md).

## Where the skin is and where it is not

- The "stretched" cut slopes beside the roads (michi, 2026-10-22, "burroni") were NOT the steep skin: the skin stopped one
  terrain square short of the road (solid = road footprint dilated by 1), and the cut face right beside the road (5-7 m
  in ONE 1.5 m square) stayed bare terrain, its colour projected from above in vertical streaks. In render3d the bare
  terrain and the skin both look like smooth grey sheets: check what a surface is by listing the meshes within a few m
  of the point and by rendering once with the skin items emptied. steep_skin.foot now runs the skin into the road
  (under its surface, ROAD_DIVE), and the faces over ROCK_DEG are rock (v3.1). The skin is round: only 5 % of it is
  steeper than 55 degrees, so a rock threshold taken from the real cuts (60-80) leaves almost no rock.
- Visual review of v3.1, group 3 ("scarpate stirate", 2026-10-25): most of the ~50 stretched cuts had NO skin at all
  (0022, 0338, 0548, 1011...): their steep vertices all lay within one or two squares of the road, inside `solid` (road
  dilated by 1), so skin_mask never seeded them and foot() only runs on from a skin that exists. 23,000 vertices over 50
  degrees near roads were bare terrain on the v3.1 zip. Before changing a texture or a threshold, check whether the face
  in the screenshot is the skin or the terrain: rasterise the near skin triangles over the terrain slope on a top-view map
  (mp_steep_bank_far parts index their own g1/g2 arrays: optimize_level.parse reads only the first geometry, so a probe
  that takes every part of a skin DAE gets triangles of 200 m). Seeding every steep vertex of the ring cost +48 % skin
  triangles; only those over STEEP_ROAD (45) and halving rock edges only over SUB_DZ 1.5 m: +11.6 % (19.4 -> 21.6 M).
  Halving edges alone did not round a face beside a road (0439): within ROAD_CLAMP the lattice was set to the terrain's
  facet and the relief capped at 12 cm, so it stayed one plane however finely cut. Now the clamp holds only the foot
  (CLAMP_HAB) and the relief may reach part of the clearance to the road edge (RELIEF_CLEAR); skin points over a road
  surface stayed 7 (none over 0.3 m) on the whole map. Each try = steep_skin on the whole released level (12 min) +
  renders (10 min): compare against a "before" run of main's steep_skin on the same copy (the step lowers the terrain
  again on a released level, so the released skin is no fair "before").
- The green and brown "teeth" along the foot of the rock cuts (G1 of the v3.1 visual check, ~45 points, e.g. 0277 at
  2290,5649) were the SKIN, not terrain poking through it: sampled every 25 cm the terrain was under the skin
  everywhere (max 7 cm). Within ROAD_CLAMP (1.5 m) of a road the skin was clamped to split_max of the terrain + EPS
  (against the issue #15 lip), and where a road runs across the terrain grid its carve leaves the foot of a cut as a
  staircase (road level, then 2-3 m up one square further): the higher split of those squares is a row of pyramids
  one square apart, and the skin copied them. First tries that failed: blurring the normals the rock/earth line is
  told by (the teeth stayed, the narrow faces lost their rock), blurring the rock weight alone (teeth stayed: they
  were geometry). Now steep_skin.foot_line draws a line up from the TRUE road edge (a FOOT_FINE raster of the road
  surface; the terrain-vertex footprint steps across the road too) and lower_under lowers the terrain under the
  whole skin until no split of a square stands over it, the road's own vertices outside its surface included. The
  first version of that left the terrain up to 3 m over the skin 25 cm outside the road edge: the line went on down
  under every road, also where the bank falls away from the road (the skin comes up to its edge from below) and
  under the terrain under the road. Check a skin change with the dense terrain-vs-skin sampling outside the road
  surfaces (both splits, 25 cm), not only in renders. Preview harness: run steep_skin_step on a cp -al copy with
  the tile loop limited to the tiles of the view (one tile 3 min, the whole map 13-16 min).
- G1 points NOT from the skin: 0570 (2134,3110) is a ridge of 2-3 terrain vertices 2.4 m over the road at the edge of
  an embankment with no mesh over it, the same in v3.0.40 (likely a DTM wall smear of a wall the level does not
  build); 0328 and 0091 are teeth at the foot or top of walls (walls.carve_terrain lets a terrain square rise across a
  wall "as a short bank of earth at its foot", which along a diagonal wall is a saw). Not fixed in the G1 thread.

## Skin over the road

- Clamping the skin lattice under the road surface was not enough (review of 92bf0fd): the rock relief moves points
  along their normal, sideways onto the road, and clip() cuts new points in along the edges. 3,553 points stood over a
  road (645 by more than 3 cm, worst 0.60 m). Clamp the FINAL points of every material after the clips (tile_mesh),
  only up to ROAD_LIFT_MAX over the road ("near" surface: never pull the skin down to a road in a gallery below), and
  keep the relief small within 2 m of a road (RELIEF_NEAR). The report counts the points before the clamp.
- road_obstacles (check_level) cannot run on a released folder in the cloud: it needs network.load() data in WORK. The
  steep_skin report's skin_points_over_road stands in for it for the skin.

## Colours and textures

- Pale yellow-green patches with sharp edges on the meadow slopes of the Magliaso-Pura road (michi, 2026-10-25, hairpin
  near (-200,-215) and below Pura near (-240,50)) were the steep skin's EARTH (t_steep_bank_b: light beige with bright moss
  blobs and roots), laid on every bank between STEEP and ROCK_DEG, also on grass slopes, not a terrain layer. Under the
  skin the terrain layer is mostly Bank (the steep vertices), which says nothing about meadow or wood: take the layer of
  the nearest non-Bank, non-paved vertex. First fix: a grass texture of the skin's own in the meadow's colour. michi: "non
  mi piace, non si deve vedere differenza": no mesh looks like the terrain with the game's GroundCover grass. Now the finish
  step skin_grass (steep_skin.py, after steep_yards) removes the skin earth on meadow ground (15 % of the skin, 41 tiles
  whole), turns the Bank vertices under it into the meadow layer beside them (so the grass grows) and drops the skin's
  bushes there; rock (> ROCK_DEG) stays. It is not idempotent (the relayered vertices make more meadow: a second run took
  another 0.4 %): run it once on a zip. michi's in-game colours matched the v3.1 skin (EARTH_MIX 0.45) with the vertex
  colours taken as sRGB multipliers: a screenshot may come from the release, not the nightly; check which first.
- The pale grey-green banks all over the map (whole hairpins, every cut in the woods, 0456 at -3872,119) were the
  terrain skin's colour, not its rock: steep_skin.BaseColours looked a layer's colour map up as
  `t_base_<layer>_b.png`, and the twins added later (understory: ForestFloorVerge/Light, forest_mosaic: ForestRock,
  BankWood) have no such file: their vertices took a flat 0.55 grey, which EARTH_MIX made pale. Read the map from the
  level's terrain materials (baseColorBaseTex). A step that adds terrain layers must check every reader of layer names
  (BaseColours, render3d._layer_colors, groundcover lists), not only its own.
- The skin runs into the road (FOOT) and its colours are blurred over 3 squares: the light Asphalt/Concrete layer under
  the road meshes greyed the foot of every bank. The skin takes the nearest natural layer's colour (BaseColours.ground).
- With the colours right the skin was still about twice as bright as the forest floor round it (pale patches with a
  sharp edge, 0192/0509/0519): EARTH_MIX 0.45 pulled every colour towards EARTH, a light beige. Three rounds of renders
  to settle it: the terrain's brightness alone (as dark as the forest floor's macro colour, 62 sRGB, darker than the
  detail-textured terrain beside it), times 1.35 (meadow banks still pale beige: the desaturation, not the brightness,
  made the edge), then EARTH_MIX 0.25 at the terrain's luminance + EARTH_LIFT 0.08 (steep_skin.earth_colour). A full
  steep_skin rerun + renders is about 40 min in the cloud: try a tint on a few lattice colours against the ground
  colours of the review points first, and check it against the ground beside it, not alone.
- Cut slopes patchy and low-res (michi's v3.1.1 screenshot, 2026-10-25, "rendi più omogeneo e alta risoluzione"): three
  causes in steep_skin. (1) The earth texture was 512 px over 3 m with bright green moss blobs and root lines: the
  same blobs every 3 m on every bank. (2) Each face took the projection axis it is turned to: on a rock face about 45
  degrees to x and y the relief flipped the axis from one triangle to the next, a patchwork of seams. (3) The rock
  texture's mean was 150 and the earth's 205 (and yellow, 225/212/167) for the SAME vertex colour at the line where
  they meet: a 27 % brightness and hue step along it. v3.1.3: textures 2048 px over 6 m, one mean (180, the earth
  nearly grey), axes from normals averaged over 4.5 m (smooth_axes), a cut-out fringe of earth over the rock in 5
  bands that nest (one alpha texture, alphaRef per band: border), the rock's moss calmer away from the line. A
  built level gets it from the finish step skin_blend (6 min, no-op after a build; the steep yards keep the old
  texture as t_hard_bank_*). +9 % skin triangles (the fringe), FPS not measured in game.

## Steep yards

- The "asphalt on slopes" (0030, 0160, 0161, 0399) were survey yards (altro_rivestimento_duro) meshed on the DTM, which
  smears walls and terrace edges into slopes: 14 ha of mp_hard_asphalt at 20-60 degrees in v3.1. Finish step
  steep_yards (after steep_skin) gives yard faces over 18 degrees (32 %) the skin's earth (mp_hard_bank, same geometry);
  24 degrees missed the light ramp of 0399, mostly 10-20 degrees.
  The skirts (over 72 degrees) are left alone. Mean slopes per material lie: area per slope band is the useful probe.
- steep_yards (#97) gives a road_m shape vertex colours for all its faces as soon as one yard face in it turns
  mp_hard_bank: the road meshes grew 1.15 -> 1.40 GB (+22 %) for the same triangles (the level +0.36 GB, the zip only
  +16 MB). Writing the colours only into the mp_hard_bank part would save it.

## Size and side effects

- The skin's 90,000 bushes made check_level forest_floating jump 3,751 -> 31,847 (build test v2, 2026-10-23): canopy.check
  measured items against the terrain and mp_fill only, and the skin stands up to metres over the terrain. On the v2 zip
  every bush was 8 cm into the skin (PLANT_SINK), none over it. canopy.skin_height now reads the skin as ground (one
  tile at a time: the whole skin, 20 M triangles, in one TriSurface was OOM-killed in the 15 GB container): 1,690. A
  new kind of surface things stand on must go into every check that measures "ground", not only into its own step.
- The skin DAEs grew +51 % for +25 % triangles (v2): the rock/earth split, the clip along rw = 0.5 and the per-axis
  projection add vertices (0.59 -> 0.72 per triangle), and write_dae repeats every corner index 4 times in <p> (56 % of
  a skin file). One index per corner (all inputs at offset 0, valid COLLADA) measured -42 % on 80 tiles: not applied,
  it needs a load test in the game first (it would change every mesh of the map).

## A tile wholly under a road stopped the zone (2026-12-23)

- Zone ti_0_0 died in steep_skin after 97 minutes of finishing steps (`IndexError: too many indices`, tile_mesh): clip_road had
  dropped every point of a tile and clip returned `np.array([])`, 1-D. clip now keeps the columns of empty arrays
  (tests/test_steep_skin_empty.py). The Malcantone never has such a tile. All the steps before it were lost: a failed
  finishing job keeps nothing.
