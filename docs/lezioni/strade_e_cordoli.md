# Roads, kerbs and asphalt

Road seams and sags, pavements and kerbs, roundabouts, paved edges, road wear and asphalt age.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Tyre punctures, seams and sags (road_seams)

- In BeamNG 0.40 a puncture is a tyre beam breaking (vehicle/beamstate.lua, beamBroken: `beam.wheelID` -> deflateTire):
  a sharp impact on an edge, never a ground model. Look for vertical edges the wheels can hit, not for materials.
- The "hole on the right before Pura" (michi, 2026-10-25: uphill, right side, after the third main curve) was a 22-26 cm
  step along 40 m between two asphalt pieces of road_m3_-01_-01 at about (-176,-122)..(-194,-104), just after the
  hairpin: the uphill lane's outer strip was meshed lower than the rest. The whole map had 6.2 km of such seams
  (1.1 km over 8 cm, max 30 cm), each a vertical skirt with collision. Finish step `road_seams` (after `roundabouts`)
  raises the lower piece into a ramp (12 m per m of step, 0.75-3 m) with its paint/wear/islands/pavements: 1.9 km
  left, 215 m over 8 cm (corners where three pieces meet; a second pass stacked ramps up to 78 cm, not done).
- The hole of michi's screenshot (2026-10-25: "after the two hairpins up from Magliaso, right after the ~90 degree
  curve", 545,-968) was not a seam: a yard and a dirt track join the cantonale from 1-3 m below, and the corridor's
  edge row was pulled down to them, the uphill lane's edge 0.75-0.85 m under the middle over 2 m (a ramp into a pit
  beside the guard rail). road_seams.sags lifts road-surface corners inside the AI road's lane (and the carriageway's
  own edge row, half width + 0.3 m) to the middle's height minus a crossfall, and ramps what joins from outside up to
  them. Corners in the lane are sparse (rows 1 m apart, the edge row just outside half width - 0.3): lifting only the
  lane's own corners changed nothing in the cross-sections. A height test alone also lifted the lower lane beside
  the wall above Magliaso (690,-1046) by 1.18 m: a sag must be joined to the middle without a step (_joined).
  Found by 0.5 m cross-sections of every AI road (drop at the lane edge vs the middle), not by holes in the mesh:
  the asphalt was there, only too low. Render the place from the player's screenshot pose before guessing.
- First version told the two sides of a seam by connected component: the two strips were one welded component
  (joined elsewhere) and both went up 20 cm, step kept. A corner is on the low side only if it lies behind the seam
  edge (outward normal) and more than half the step under the higher face's plane.
- patch_release.read_dae reads the g-pa array of the first geometry but the triangles of all of them: on the terrain
  skin DAEs (three LODs) it made garbage triangles up to 80 cm over the road. A scan reads only up to the first
  `</geometry>` (patch_release left as it is: rewrite_dae writes back what read_dae reads).
- Not changed, also puncture candidates (checked with a 0.1 m scan across the Magliaso-Pura route): low walls 10-30 cm
  standing up to 0.7 m inside the asphalt edge (walls.drive_free skips the cantonale and keeps walls under FREE_OVER
  0.3 m: s 247-307 at (646,-972) is a stone kerb under the guard rail, (-252,85) a slab by a lamp); the 5-6 cm skirt lip
  at every outer road edge; the 12 cm traffic islands. Real kerbs puncture too: left as they are.
- Writing DAE numbers with "%.4f" grew every array by trailing zeros: strip them (road_seams._set_z).

## Humps in the asphalt (road_humps, 2026-12-24)

- michi's "poligoni sulla Magliasina dopo Pura, tipo triangoli" (asked on 2026-12-22, found on 2026-12-24 with his screenshot):
  single vertices of the road mesh, or a few in a row, 5-60 cm off the plane of the road near its outline. The first search
  (2026-12-22) looked for holes and for asphalt higher than in v3.4 and found nothing, because v3.4 had them too. To find a
  defect in a surface compare it with its own surroundings, not with an older version.
- What did not work: the median of the neighbours (flags every bend and every slope); a vertex against its neighbours one by one
  (a hump of three vertices hides its middle one); counting the vertices of the lips and skirts as dips. What works: the
  plane most of the surroundings agree on (many planes through three of them, the best one refined), groups of wrong
  vertices moved together, and only if the creases round them fall to less than half.
- The tops of the roads have a texture mapping of their own (u, v = x, y times a constant); the lips of road_lips do not. That
  tells the two apart in a released level, where they share the material (road_humps._planar).
- A vertex moved in a road shape must move in all three details, in the far copy, in the collision shape (materials merged) and in
  what lies on it (paint, wear): level_shapes.moved and road_humps.Lift do it by place, not by index.
- The single vertices were only half of it. The triangles after Pura, at (-694, 936): two pieces of the Cantonale lean to
  opposite sides. Where they meet inside one mesh the squares on the border have corners of both pieces: a row of tilted
  triangles, light and dark in turn, 0.1-0.2 of slope from one to the next. Where they overlap, a strip of the lower one stands 0.4 m over
  the edge of the other. On the whole map: 62 km of such edges and 3 km of steps between two pieces (934 places). road_seams leaves
  steps over 0.30 m as another level, road_humps found no single wrong vertex: both pieces are right by themselves. I had
  called the defect solved after the first pass, from pictures of two other places on the same road: check the fix at every place of the
  screenshot's road, and draw the slopes from above (hill shade), which shows such rows at once.
- And a hole in the left edge of the same road at (-740, 601): 4 x 7 m, up to 2 m deep, where a stream goes under it. The cells of the
  road's height took the bed of the stream. I found it only by listing the sharpest creases along the whole road (AI nodes within 6 m), not
  by looking at the places I knew.
- road_steps (the second pass inside road_humps) solves the heights round steps and teeth as one bent plate tied together at the seams.
  What went wrong on the way: without guards it moved a ramp to another level by 1.5 m and tilted narrow pieces up to a slope of 2.8; with
  vertices far from the plate losing their hold (needed to fill the hole) a hairpin floated 1.9 m away, because all of it was loose. Now a
  vertex gets loose only if most of the road within 7 m stays, and what would move over 0.6 m (2.2 m where a face is steeper than
  45 degrees), or would leave a pavement, a new step, a sharper crease or a steeper face, stays as it is, with 4 m round it.
- Look at every place that moves most (rsview: two hill shades side by side, 18 places on a sheet): 49 places over 0.6 m, five minutes, and it
  showed driveways that end on a pavement, which the numbers called a success.
- From above a wall is a thin line: one of those 49 places, (-4467, 1190), looked right from above and is wrong from the road. A strip of
  asphalt at the foot of a retaining wall belongs in the mesh to the road on top of the wall; it was lifted to that road by 1.5 m and now
  leans against the wall. Looked at 40 more from the road, before and after side by side (the vertices with a wall in plan between them and
  the part of the road that stays, 344 places): this is the only bad one, so it stayed in the nightly. For a next version:
  such vertices should stay.
- road_humps.Mesh took the vertex numbers of scipy's connected_components (int32) into the keys of the edges (first * count +
  second): over 46,341 vertices they overflow without a warning, and some 5,000 of 6.7 million edges were taken for others. Cast
  labels to int64 before arithmetic (tests/test_road_steps.py has a mesh of 90,000 vertices).

## Edges of the asphalt (edge_bites, edge_lips, 2026-12-24)

- The outline of the roads has notches, slits and steps 0.2-1.5 m deep where the road polygons were joined, some 7,000 over the map.
  I first put them aside as "there in v3.5 too". Measured, one ground had made them worse: the skin lay in many of them, a
  terrain square of 1.5 m cannot (bites deeper than 25 cm in 247 blocks: 265 in v3.5, 377 with one ground). A defect that was
  there before must still be measured before and after.
- The lips of road_lips have the material of the road and normals of 0.91: a step that takes "road material, looks up" for the top of
  the road takes them, too. Two steps made that mistake on the same day: edge_bites found two levels at nearly every bite and filled
  nothing, straight_lines laid 8 km of line on the lips. Ask road_humps._planar (the texture mapping) or a normal over 0.93.
- Filled by a closing with discs of 2.5, 1.0 and 0.4 m. Pieces over 2.5 m2 are no fault (the green between two roads). What went
  wrong in the first pictures: a slab behind a wall (now the road beside a piece must not lie under the wall), a slab over the drop at
  the end of a wall (now at most 1.2 m of drop), and a dent of 5-9 cm left in every filled notch (shapely's disc is a polygon and
  touches inside of the corners: fill the hull of the rim plus 0.3 m of edge at both ends).
- road_lips leaves the skirt upright where a slope would fold (the inside of a tight corner, the round end of a green) or
  where it did not reach the ground, column by column: teeth with dark gaps between them. edge_lips lays the missing slopes in front of
  the skirts on the final ground, two stretches with one foot at each corner, and goes on for one stretch under the old slope
  beside it (1.5 cm lower): without that a slit stayed at every joint. Short upright gaps deeper than 15 cm along 29 km of edge
  (120 blocks): 184 in v3.5, 334 after one_ground alone, 126 with edge_bites and edge_lips.
- edge_lips must run on the ground as it is at the end: after one_ground on a released level, after road_lips in a build.

## Tyre punctures: wheel_ramps (2026-12-24), made without a test of its premise

STATE: NOT SOLVED, stopped by michi on 2026-12-24 ("gomme in un secondo momento"). wheel_ramps is not in the build. Start again with
the fifth test, which is ready and was never run (last point of this list of tests).
Other way, asked by michi the same evening ("si può disattivare il fatto che le gomme si bucano? solo quello"): the mod's extension
`magliaso_gomme` (mod/lua/ge and mod/lua/vehicle/extensions/magliaso/gomme.lua) gives the beams of the rubber an infinite breaking
strength (`obj:setBeamStrength`) in every vehicle on our maps. The game deflates a tyre when any beam with a `wheelID` breaks, there is no
switch for it. Test: `kit.ps1 -Test noburst`, `use installed`. First version, only the rubber's beams made unbreakable: still 7 of 16 throws
with a flat tyre, because a broken beam of the RIM deflates the tyre too. With the rim's beams hidden from the puncture code 0 of 16,
against 14 of 16 without the extension; rims, body and suspension still break. The present form (beamstate.beamBroken wrapped for the one call,
nothing changed for good) and the loading by the mod's modScript are still to be tried in the game.

- FIRST GAME TEST: 26 of 50 throws ended with a flat tyre with the ramps, 26 of 50 without. The whole step was built on the idea that
  vertical edges cut the tyres; nobody had looked in the game where a tyre goes flat. Next time first record in the game where
  and at what a tyre goes flat (extensions.hook 'onTireDeflated' in the vehicle), with flat asphalt as the control, then build.
- SECOND GAME TEST (where the first tyre goes flat): sliding over smooth asphalt 0 of 36 (0, 50, 90 degrees, to 80 km/h); every one of
  the 10 places with a flat had a collision step where the wheel was, as low as 3-4 cm (p08, p29), and the 24 degree ramp on it did
  not help (18 of 43 with, 16 of 42 without). So the edges ARE the cause and the ramp was too steep. 50 degrees of drift: about 2 of 3
  throws, 15 degrees: about 1 of 10. In the game one broken beam of a wheel is a flat tyre (beamstate.lua, beamBroken).
- A flat "6 m before the edge" was not "something else": the approach had other steps (2.4 m to each side, make_plan had looked only at
  five lines and at the ramped surface). Look at the height profile under the wheel before naming a cause.
- THIRD GAME TEST (one step on a smooth floor, 50 degrees of drift, 4 throws each): vertical 2 cm 0, 3 cm 1, 5 cm 2 flat tyres (all at
  80 km/h); slopes of 3, 6 and 12 degrees, 3-12 cm high: 0 of 32. TAN is therefore 0.21 (12 degrees) and LIP_MIN 2.5 cm. A height too big for
  12 degrees within 1.2 m takes the gentlest slope that reaches the ground. New edges on paved ground 2.6 -> 5.5 km (longer sides)
  against about 1,040 km of steps with a ramp.
- FOURTH GAME TEST (those ramps of 12 degrees at 18 real places, `-Test again`): 21 of 34 valid throws with a flat tyre with the ramps, 17
  of 32 without; four flats only with the ramps (p10, p21 twice, p23), none only without. The ramps still cut the DAMAGE of the car a lot
  (p22 80,017 -> 347, p15 and p25 too). In the files the ramp is a clean 12 degree slope at the places looked at (p03, p14, p21); p11 has a
  piece without a ramp (7 cm). Ramp and pavement are ASPHALT like the test floor, so it is not the ground type.
- HYPOTHESIS, NOT TESTED: the test floor was ONE surface; in the map the ramp is a second sheet over the ground and the old vertical face,
  which both go on below it, and its foot goes under the ground. A tread node pressed a little into the ground may get under the sheet
  and catch the old face. The fifth test (`kit.ps1 -Test layers`, `make_layers.py`, about 6 minutes of game) builds the same 10 cm step in
  seven ways to decide it. If it is so, the ground and the face under a ramp must be cut out of the collision shapes (perf_collision
  makes them) and the ramp welded to them; another sheet on top cannot work.
- The third test looked like the answer because it left out what the map has: a bench must first repeat the failure it is meant to explain.

- road_seams, road_lips and perf_joints each took one kind of vertical edge away and michi's tyres still went flat. A scan of the
  COLLISION of the whole v3.5 (all shapes, not only the roads) found about 1,200 km of borders with a vertical face of 2-45 cm
  within 1 m of paved ground: yards and drives (`mp_hard_*`, left out of road_lips because a visible slope looked odd on their
  long edges), the pavements' 12 cm kerbs (71 km), low walls, islands, footpaths, bridges. Measure what the physics sees, on the
  finished level, before saying that a cause is gone.
- The fix does not touch those shapes: an invisible collision-only ramp of 24 degrees in front of every such edge, whoever made it.
  A new step that makes an edge needs nothing of its own: wheel_ramps runs last and finds it.
- In perf_collision's shapes all the asphalt is called `mp_road_asphalt` (one name per ground type): yards cannot be told from
  roads there. The first reading ("269 km of road edges, road_lips did not work") was wrong for this reason.
- The first version (e4f1508, handed over and called back the same day) was judged only by "how many old steps are left" (506 -> 59)
  and looked done. Two independent checks found what that number cannot show: 55 places in lanes with an invisible ramp over
  45 cm high, 6 km of ramps of walls over 20 cm on the road, 36 km of NEW vertical edges at the sides of the ramps. For anything
  invisible measure also the harm: height over the base ground in the driven lanes, and edges that were not there before.
- Causes: a piece was built when one of its three places had a foot and borrowed it for the others (a wall that rises got a ramp
  of up to 0.9 m); each end looked for its foot alone, so the foot line hung over the ground between them; the limit for
  walls was tested 3 cm from the wall only; the distance to the road at the middle of a border of 30 m.
- Now: all three places or no ramp, one slope and one length per cell, the foot always under the ground, cones turned round an open
  side until it is covered. In lanes 12 -> 1 m2 over 45 cm, new edges on paved ground over 5 cm 5.7 -> 1.7 km.
- The sides that stay open are at the top of steep banks. Making the feet of neighbouring cells equal (one long strip) gave 15 %
  fewer triangles and twice as many new edges: left out. decimate() may move the upper line by RIM only: 8 mm made a crack along
  the kerb in which the probe still found the whole step.
- Walls higher than KERB_MAX (20 cm) on the asphalt keep their side and can still cut a tyre, as in reality.
- The Ticino makes its collision again while one drives: `road=3, tile=256` (only beside driven roads, smaller shapes) gives
  0.5 M triangles on ti_0_m1 instead of 1.46 M.
- `ruff_check.py` says "no new findings (0 in the baseline)" and "fixed ..." for everything when ruff is not installed: check
  `python -m ruff --version` first.

## Pavements and kerbs (sidewalks)

- Stone kerbs (`stone_kerbs.py`, 2026-12-31): michi found the pavements ugly. They wore the asphalt of the road (`mp_sidewalk`) and their
  kerb was a flat grey band 12 cm high with a sharp edge, so from the car they could not be told from the road. The step puts a granite
  stone along every edge at a road (top 15 cm, rounded edge, face with joints every metre that run on round the bends) and an asphalt of
  its own, finer and darker, on the rest. Both pictures are ours (`kerb_textures.py`). It lays nothing on the road: the pavement
  gives up the width, so area and height stay.
- Cost, measured: Biasca (ti_1_5) 219,505 triangles before, 203,162 after near, 165,606 from 90 m on; Lugano (ti_1_0) 1,981,291
  before, 1,990,133 and 1,634,183. The stones are paid for by the vertices left out on straight edges.
- A narrow pavement cannot give 16 cm on both sides: vertices are squeezed only as far as no face flips (278 m in Biasca are narrower).
- Rounding the ends of a run of stones opened a small gap to the lowered kerb: the end stones are square now.
- First picture of the asphalt: grain too coarse and too much contrast, and as light as the road (mean 121 still was not enough, 104 is). Judge it in the game from the driver's
  eye, not as a flat picture.
- The game's relief of CONCRETE (air holes, cracks) looked wrong on the kerb close up: `mp_kerb_stone` has no kind in `surfaces.gd`.
- A pack made from the new slice and the OLD base showed the stones and the pavement plain white: the slices hold no materials, the base
  (`region_base.py`) gathers them and their pictures from the zones. After this step the base of `ticino_all.yml` must be made again too
  (never `[no base]` alone) before BeamNG or the Godot export reads the zones.
- Driven in the Godot game at one lowered kerb in Biasca (15 and 40 km/h, 20 and 50 degrees): the car climbs as before, the
  jolt a little smaller (14 instead of 16 m/s2 at the worst).
- Pavements level with nothing (ti_1_5): `pavements` moves only stretches with a steep face, so a flat one 0.3 m under its road, or 1 m over it, stayed.
  `stone_kerbs` calls it first with `flat=True`, for those alone (SUNK, TALL, OTHER): 323 m of bad edge became 190 m. The rest is no fault: the
  pavement is right with one road and touches a second one at another height (6939,41042; 8056,45025), or it is the walkway of a bridge, 0.3-0.4 m high.
  A plain second run of `pavements` on a finished level moved many right stretches: do not do that.
- Pale and dark patches with sharp edges on the yellow bars (michi's picture, Agno, ti_0_0 2497,1554; 2026-12-31): the paint lies 20 mm over the asphalt,
  the wear 3-19 mm, but `road_wear.clear_of` lifts whole triangles of wear over the crests of the road, up to 20 mm OVER the paint. `street_ground` lifts every
  piece of paint over the wear under it (at most 45 mm; 17,500 m2 in ti_0_0, 23,700 in ti_1_0, 1,400 in ti_0_9). At that cap a second run would lift again, so
  the step leaves a level alone that has `mp_yard_asphalt`.
- Forecourts looked like the road (same picture): `mp_hard_asphalt` was Italy's road asphalt. `street_ground` gives the yards in roads/surfaces
  `mp_yard_asphalt` (`kerb_textures.yard`, 12 m a repeat, lanes along the longest side of the yard). Hand-made shapes keep the old one. At a mean tone of 150 it looked
  like concrete in the sun; 137 now.
- Order: clean_ground, street_ground, piazze (it measures the lifted paint), stone_kerbs, shared_edits.
- Cost: ti_1_0 roads 3,005 to 3,021 MB raw with the new pictures, no triangle more from street_ground; ti_0_9 (a small mountain zone) 5,738 pavement triangles
  before, 5,688 near and 4,634 far after.
- v3.6 (2026-12-24, screenshot 5): a pavement between two roads at different heights was right on the side of its own road and
  climbed or fell 2-4 m to the other one (30-70 degrees, 4,900 m2 on the whole map). The first fix (every vertex to its nearest
  road) only moved the teeth: vertices at one place belong to two pieces, and between two roads the nearest one changes from
  vertex to vertex. pavements gives each stretch to one road with a minimum cut (the least steep area and earth moved) and
  repeats until nothing is left.
- What hangs on a pavement when it rises or sinks: its kerb, the skirt left in the road shapes, the wall behind (its foot must go
  deeper, its top must come up), lamps and signs. A kerb stretched down along a wall shows as stripes in its stones: where a wall
  reaches the pavement the kerb goes behind it.

- Found in the game (photo s5, 2026-12-24): a pavement "falling like a column". Its faces were level again, but kept the picture of
  the wall they had been: 70 times squeezed, or drawn out to one stripe. A vertex that moves up or down by metres takes
  its texture coordinates with it. pavements.picture_again measures the repeats per metre (0.25 is right) and lays the picture on
  again where it is less than half or more than twice that, with vertices of their own: a shared one would pull the neighbour's.
- Up to the v3.1 test zip every pavement (mp_sidewalk) was meshed flush with the road (dz 0 on the shared edges): no
  kerb anywhere. The finish step `sidewalks` raises them on the built level (works on a folder, so a zip can be patched).
- The AI roads are as wide as the carriageway: "no kerb within the AI road's half width" lowered 94 % of the kerbs
  (the kerb IS the AI road's edge). Only the part more than 1.25 m inside the half width stays flush (AI_CLEAR).
- A yard (mp_hard_*) next to a pavement is not always an entrance: the survey draws a garden wall as a line between
  the two areas, so check the walls and fences along the edge before lowering the kerb (barriers()).
- Merged pipeline shapes have their position at the tile middle with z 0: lifting objects by the ground under their
  position would lift a whole tile. Skip objects whose position z is 0.
- Props merged per tile (delineators, direction signs, OSM furniture) are not moved by changing an item position: lift
  each connected piece of the DAE whose feet stood on the pavement (sidewalks.py, merged_pieces_raised).
- sidewalks.py is not idempotent: on a zip that already has roads/sidewalks it finds no pavement in roads/surfaces.
  A follow-up to a patched zip needs its own small patch, not the step again.

## Roundabouts

- Roundabouts (roundabouts.py): the survey draws the setts round the middle as an island (islands.py raised it and put
  a keep-right sign on it), leaves asphalt under part of the middle, and the terrain makes a mound there; a green top
  on a plane cut through both. The middle reaches out to that island ring, the road faces under it go, and the top
  never goes under the highest terrain vertex round each point. The mean of an OSM ring arc is off-centre: use the
  box of the joined ways.
- "The highest terrain vertex round each point" made the greens a heap of broken faces up to 80 degrees steep, and in San Vittore the setts too (michi's picture,
  2027-01-02): a jump of half a metre from one 1.5 m square to the next. 84 of the 157 middles of Ticino. `round_greens.py` turns it round: the foot of the
  kerb gives the plane, the green is one even dome on it, and the ground goes down below (`clean_ground` only lowers, so it stays there).
  Measure: `round_greens.faults` (greens with a face over 30 degrees), 0 after the step.
- What a hand-made place builds on a middle (Manno's column, Cadenazzo's letters) fits the old green: those middles stay.

## Paved edges and drivable ground

- The "road ends on a raised slab" points of the visual check (0055, 0352, 0373, 0440, 0479, 0576, 0577): 124 of the
  128 km of paved outer edges more than 0.5 m over the ground were in the paved_edges keep-out (2 m of 1 m cells round
  walls, buildings, fences, guard rails, railway, water, parapets), where nothing over KEEP_OUT_LIFT is raised. Most
  of it was not a slab but a TRENCH: the road carve lowers the ground to 0.1 m under the lowest face within one
  terrain step, so beside (and under) a road that climbs into a slope it dug up to 1.7 m (0576), and near a wall it
  stayed. A first rule "raise where no wall is closer than the road + HOLD" (hold()) changed only 43,446 vertices and
  no render showed it; the second rule (pits(): ground higher than the road by PIT_UP within PIT_N steps, not under a
  road) does the work. Its first version compared with the vertex's NEW height and took the ground between the road
  and a wall as "higher ground": 327,373 vertices, also beyond retaining walls. Compare with the road height
  (block() now returns it). Together: 227,040 vertices, edges over 0.5 m 127.8 -> 49.9 km. 0448 and 0561 are flush
  (the line just ends), 0352 is the lake (water kept out), 0577's yard stands 6 m over the ground (over EMB_MAX).
  A rerun of paved_edges on a released level is no preview of a change: later steps moved things and the rerun alone
  raised 321,241 vertices. Run it twice (with and without the change) and take only the vertices that differ into
  the released terrain (about 15 min a run, PATCH_WORKERS=3). render3d cameras 9 m out from an uphill edge end up
  under the ground: put them on the road looking out. Do not truncate a log a running process still writes (nohup
  restarted on the same file left NULs and the old run's last lines in it).
- "Off the carriageway" is not free ground: yards and squares (`mp_hard_*`) are driven on too.

## Road wear, yards and overlays

- The big yards (mp_hard_asphalt, 172 ha) had none of road_wear's dressing: it works along AI roads only. yard_wear (after
  road_wear, it needs its overlay materials) lays the blotches, dusty edges, patches and cracks on yards of 600 m2 or
  more (452 yards, +754k overlay triangles, mostly the blotch layer). Random patch angles looked scattered: lay
  rectangles along or across a yard's long axis.
- Translucent overlay materials need `"translucentZWrite": true` (as Italy has them): without it the game draws
  them in a pass that takes no shadows, and they glow under cars and trees (road wear, 2026-10-18). DecalRoads
  draw on the road meshes only with `overObjects` set, and they do not fix that by themselves.
- With `translucentZWrite` the overlay layers of one mesh must be drawn lowest first: a higher layer drawn first hides
  a lower one drawn after it (road wear, 2026-10-20). And a band laid over the road with only 3 rows across lets the
  road's crown and crests poke through it (holes in the wear): rows at most 2 m apart, lifted where the asphalt is
  too close (road_wear.clear_of).
- Gravel at 150 sRGB (surface_textures.BRIGHTNESS) read near white with a blue cast in the game's light (0280); now 124.
  Italy's setts and cobbles at 1.0 were the brightest thing in a meadow (0367): STONE_TINT.

## Asphalt age from the photos (road_age, asphalt_survey)

- In the 2024 SWISSIMAGE the shadows of trees are 0.15-0.4 of the asphalt and new asphalt is about 0.6 of old: shadow
  masks relative to a road's own median failed on roads that lie wholly in the wood (the median was the shadow). Mask
  against the asphalt of the 1 km photo tile and grow the mask by 2 cells: the half shadow reads as new asphalt.
- The first patch search found 1,178 "patches", nearly all shadow fringes, dark cars beside light ones and road
  edges: keep only dark rectangles with sunlit road all round them (ring test, no light car next to it): 36 left.
- The two halves of a road segmented apart rarely agreed where a stretch is new, and drew a joint along the axis
  almost everywhere: a half next to a new one that is unmeasured or nearly as dark is new too (Survey._halves).
- TriSurface.height(..., "near") needs a zhint for every point: a point without a height of its own goes through
  "high" first (road_wear.top_height), or it fails with IndexError.
- road_wear.outer_edges counts the edge against a pavement as a joint (the pavement is in Sall): kerbed edges never
  reached the drains; they are found on their own (outer_edges(..., Sk=...)).
- Mapillary's map features over the bbox of the AI roads: 89 drains, only about 20 near the map's roads (the bbox
  takes in Italy and the hills): the drains come mostly from the low points of kerbed edges.
- The sidewalks patch moved the pavement tops from roads/surfaces to roads/sidewalks while the road_age patch was
  queued behind it: road_wear would have seen no kerb on the patched zip (crumbled edges along every pavement). A
  step that reads another step's meshes must read them where either order of the finish steps (build or nightly
  patch) leaves them; cancel a queued nightly patch when the zip changes under it (run 39975412003, cancelled).
- Do not point a new material at a game texture the level never used (Italy's t_thin_damaged_edge): game_paths
  does not know where 0.40 keeps it, and a missing texture is a hole in the road. The crumbled edge is drawn here.

## Guard rails (rails_fix, 2026-12-24)

- The 3 m guard rail pieces did not meet: 563 of 4,009 joints of the v3.6 test zip had a step over 5 cm, the largest 131 cm. Each
  piece was pitched on a line read from the road before later steps moved its edge. `rails_fix` lays every run again with
  shared joints along the finished edge: no step over 5 cm left, pieces standing in the asphalt 67 -> 2.
- The step came from an unfinished commit (dbe3fcbd, branch claude/sleepy-mendel-bbtznt) that only read the scene's shapes. On a
  released level the fine road shapes are in stream/t_*.json and the step stopped there. It reads them with level_shapes.LevelShapes
  now. Its SKIP pattern had `_near` in it: left there it would have dropped exactly the streamed pieces.
- It runs after road_humps, pavements, wall_tops and one_ground (they move the edge and the ground), before race_ground.
- The rails moved to the edge of the road ran through the panel fence of salita_bosco (444,-949): the places modelled by hand
  (props/..., without the props_* signs and posts) open a rail now, as houses do.
- 280 old pieces have no new one within 2 m. Most had slid down the bank and stand at the road again; the others were across yards, on
  level ground or inside walls. Check the "opened" list of the report after a change of the thresholds.
- Not taken from the same commit: tyre_edges (wheel_ramps does it) and road_buildings (buildings out of the lanes, not reviewed).
- `magliaso_gomme` as released in v3.6.1 (the wrapper, loaded by its own modScript from a mod zip) tried in the game on 2026-12-24: 0 flat of 16,
  lowest pressure 196 kPa (204 at rest), 896 rubber beams on the ETK 800, no Lua error. Not tried: other cars, traffic, BeamMP, spike strips.

## Dirt roads (dirt_roads, dirt_textures, 2026-12-28)

michi: all the same, not natural, bare terrain earth would look better. Now: new ground pictures and one translucent band along each
road. Runs on a finished level (swap_buildings, last), about 4 minutes a zone (2 workers); zipped about 120 MB for the whole Malcantone and for ti_0_6, 93 of it pictures, the same in all zones.
- **Photographic textures could not be fetched**: Poly Haven and ambientCG answer 403 from the cloud container, and fetching them by
  a workflow was refused by the permission check. The textures are drawn by dirt_textures.py. Photographs need michi's yes.
- On the released Malcantone the scene only holds the `_far` copies of the road shapes; the near ones are in stream/t_*.json.
  perf_view does not draw those: my first renders showed one flat colour before and after. Add the near shapes to the viewer first.
- **White and black stains in the game** (michi's picture of the nightly v3.7, 2026-12-28): the ground materials had a tone picture of
  ours as `detailMap` with `detailBaseColorMapStrength` 0.6. The game lays it on far harder than its numbers suggest, and perf_view does
  not draw detail maps at all, so no render could show it. Now the game's own t_macro_asphalt_detail, as on the asphalt. A new material
  property that the renderer ignores must be seen in the game, or be one the level already uses. `mend_tone` repairs a finished level.
- **Ridges, holes and points where dirt roads meet** (the same picture, (-884, 1141)): in the road meshes since before the bands (v3.6.3 has
  them). A vertex of the outline had the height of the path above it, 1 m over the terrain. dirt_joints brings such vertices down with
  road_humps' tools. Mistakes on the way: (1) on banks steeper than 38 degrees the lowered path went under the skin of the bank
  (steep_skin): looked worse, those stay; (2) cv2 used in the parent process hung the processes forked after it (0 % CPU, no
  message): cv2.setNumThreads(1) first; (3) a hole narrower than 1 m is several pieces in a raster of 0.25 m, so its size is taken from
  the outline of the faces, not from the raster.
- **Earth on the carriageway** (michi on the first mended render of the same junction: "qui dovrebbe esserci la strada non la terra"): the
  polygons of a wide dirt road had taken half the lane of the paved road. I had only covered the pointed bit and called the junction
  done, without asking what the place looks like in reality. The road's own line (AIRoads, from swissTLM3D) ran over earth there;
  `carriageways` gives a paved road its full width back wherever that happens (24 roads of the Malcantone). Look at the orthophoto before
  calling a junction right: beamng/verifica/orto/list.txt fetches crops through a workflow, in under a minute.
  First try: a gravel car park (52, 4606) got a triangle of asphalt, because UNPAVED leaves out mp_hard_gravel (yards) and all the rest
  counted as asphalt; the orthophoto showed it. `dirt_joints.kinds` tells gravel, asphalt and other paving apart.
- michi 2026-12-28, first version: earth roads good, gravel roads and paths "troppo tutto uguali". One band for a kind of road is not
  enough: gravel and paths now have varieties that take turns every 24 to 55 m, and a path over 2.3 m wide gets two wheel tracks.
- A picture 2 m wide stretched over a path 4 m wide turns stones and blades into stripes. The path pictures are 3 m wide and only for
  paths up to 2.3 m; wider ones take the pictures of the roads, whose sides keep their scale.
- road_wear.clear_of drops faces more than 0.10 m over the road; on uneven earth that made holes of 2 to 3 m in the band. Rows are
  added where the road is uneven (refine) and the limit is 0.15 m.
- The half width read from the raster is about 0.15 m too large (cv2 fills the border pixels): the grass floated beside the road.
- The step stopped on Lugano (ti_1_0): where the terrain is opened (car parks, tunnels) its layer is 255, which is no index of
  `ter.names`. `in_wood` handles it. The copies tried before (Malcantone, ti_0_4, ti_0_6) did not show it: try a zone with opened ground too.
- Three corners of its own for each face cost 87 MB; shared corners (welded) 54 MB. Places in steps of 1 mm and directions in steps of
  1/256 (rounded, cdae.round_directions) take another 30 % off the zip; leaving out every second row where the road is even only 4 %.
- A "ground" file and a band file with the same name overwrote each other: the ground pictures are called t_sterrata_base_*.
- `TILE_WORKERS` is 1 unless set: without it the step takes three times as long.
- mp_ballast (railway) uses t_road_gravel: the old pictures go only when no material names them.

## The Cantonale Magliaso - Pura from open data (cantonale_axis, road_profile, guard rails; 2026-12-30)

- The carriageway of the survey ends askew at the edge of a zone: the profile read a sliver 0.45 m wide there and held it
  for 1.3 km beyond (ti_0_m1). A run narrower than road_profile.LEAST is no carriageway; test a new profile on a zone,
  not only on the Malcantone.
- The guard rails once measured one by one are gone. guardrail_mesh.py puts them on the motorways and ramps, beside the
  main roads where the ground falls ROAD_FALL m within 6 m, and as the open photos show the edge (street_survey.py). On
  ti_0_m1 the rule alone gives 7 runs, 275 m, in its part of the Malcantone: few on purpose, a wrong rail is worse.
- guardrail_mesh reads the roads as Collada: on a released level (cooked .cdae) markings_net.road_tops finds nothing and
  says so with an empty array, not an error. To try it there, take the faces with level_shapes.LevelShapes.

- The rails by rule missed the whole road Magliaso - Pura: ROAD_CLASSES starts at "6m Strasse" and swissTLM3D has this
  main road as "4m Strasse". It showed only when colomba_tornanti stopped two zones after 1.5 to 3 h ("too many indices
  for array"): its banners hang on the rail of the first hairpin and the list was empty. Now a 4 m road that runs along
  cantonale_axis counts as a main road (on_cantonale; about 670 m of rail more in ti_0_m1), the hairpin's outer rail,
  seen in michi's own photo, is in dati/rails_a_mano.json (goes before what the street photos say), and the step leaves
  the banners out with a line in the log where there is no rail. Lesson: after a change of rule, compare the new rails
  with the rails of the last level road by road, and look for the hand-made steps that hang something on them, before
  the build.
- The rails are laid in the stages (build_level.py), not in a finishing step: after a change here "[zone finish]" is
  no use, the zone needs its build from the start.

## Lugano in michi's five pictures: low walls, wear, tones (low_kerbs, stone_kerbs, street_ground, 2026-12-31)

michi: "u see how wrong this looks?", then "migliora dappertutto proceduralmente". Pictures from the Godot game, places in ti_1_0.
- **The kerb of the island at Piazza Indipendenza was a wall of the survey**: rough blocks with a saw-tooth top. A wall top of which at least
  35 % of the outline has paving beside it and that stands less than 0.45 m over it is a kerb. `low_kerbs.find` finds them (5,534 in Lugano, 252 km of
  outline), `stone_kerbs` takes them out of the walls and builds them in granite: 1.02 million triangles become 0.35 million.
- The top of such a wall saws up and down by 5 to 20 cm. A running median flips from one side of the saw to the other; a plane fitted
  without its outliers (`even`) gives the clean edge.
- The gaps up to 0.9 m between a pavement and the wall behind it are closed (`fill`, 857 m2 in Lugano).
  I first took the ground coming through the pavement for the cause of the grass there. Measured: 2 m2 of 410,000. Measure before naming a cause.
- **The wear was the heaviest thing of the roads**: 11 of the 13 million marking triangles of ti_1_0 are road_wear and yard_wear. Now drawn from 240 m on.
- Tones, linear: road 0.20, pavement 0.24, wall tops alike, all white in the sun. Now pavement 0.21, yards 0.165, granite 0.30; the carriageway is
  darkened in the game (surfaces.gd, about 0.085). Two threads were about to darken the same road: agree on one place for a tone.
- Slow: `own_street` went through the faces of all pavements once for every AI road (over 6 min in Lugano, now seconds, all roads in one call);
  `faces_of` built its search tree again for every wall mesh. `find` over all of Lugano at once was killed at 13.7 GB while the slicer ran: by squares of 256 m it takes 3 GB.
- **The car park under Piazza Castello** looked like an empty grey box from the square: its floor was one flat colour. It is asphalt now;
  `rampe_lugano` changes it on a level that already has the car park.

### The pavement in front of houses (michi's pin at Magliaso, "it's horrible", 2026-12-31)

- One grey surface with wide soft smears, no structure, no edge at the house. The smears came from the clouds and patches that the game's shader lays
  over all asphalt (detail.gdshaderinc; pavements have weak ones of their own now), and our first picture of the pavement had soft clouds as
  well. The new one (`kerb_textures.walk`, 6 m a repeat) has grain, joints, sealed trenches, cracks and no clouds.
- The joints lie square to the kerb: `turns` turns the picture by the nearest kerb in steps of 15 degrees. Where two steps meet the picture jumps, which on asphalt
  looks like one joint more. Not on a wide pavement: at the orange house the repairs were cut into rags. Patches under 20 m2 go with their neighbour now.
- `walled`: an edge of the pavement with a house front or a wall within 0.3 m gets a strip 0.28 m wide with the dirt of the corner, on the
  same picture as the kerb stones, so no draw call more. 39 km in Lugano. Where such an edge met a plain one in a
  straight line the band had to run out before the corner, and a front of one long edge got none at all: it runs out on the next edge now. The first pictures of Lugano did
  not show it, a view straight at a house front did. The pavement gives way for it (`inset`): nothing lies on top of something else.
- Humps: beside a wall the survey's ground is partly the wall's. At (6274, 2041) the pavement went 0.3 m up and down over a width of 2 m. `pavements.humps`
  keeps a pavement to the height of its own kerb with 3 % of fall, except beside a yard or path, on walkways of bridges and on streets of their own.
  43,800 m2 in Lugano (of 410,000), 15,200 m2 in ti_0_0. fault_count of Lugano before and after: senseless paint 402 and 11, rough low walls 5,046 and 154, grey kerb faces 1.17 million and 0.
- The step stopped on ti_0_0 with "Ring edge missing" (one needle in a wall top): `low_kerbs.union` tries other grids. Lugano had none: try a second zone.
- The disk of the container was full after five copies of Lugano: `unzip` went on with truncated files. Look at `df` before a copy, delete own old ones first.

## Broken slabs and fins (step `calm_lines`, 2026-12-31)

- "Slabs lying askew on the grass" (Lugano, 5865, 1642) were mostly no slabs but stains: when the steep faces of a yard were taken out, the wear layer
  (`mp_wear_*`) over them stayed and hung over the meadow. Around the station alone that was about 13,000 m2. Wear with no surface within 0.25 m under it
  goes. Look at the materials of a strange patch first: the edges of the yard were worked on for long before that was done.
- The yard under them had been cut out as squares of the 2 m grid, which left a staircase for an edge. The corners of such an edge move onto one smooth
  line, no more than 1.6 m along and 0.8 m up or down. Pieces of a yard steeper than 0.5, and lone ones under 16 m2 on a slope, go as well.
- The concrete fin at 6256, 2103 is a pavement between two roads that took the height of the upper one for a few metres. A pavement corner keeps the
  height of the road right beside it; what stands over that goes down. The first version tilted good corners at 5843, 1645: corners at the height of
  the road beside them are held.
- `calm_lines.py LEVELROOT --level NAME --count` counts what is left; `fault_count.py` calls the same function.
- Biasca had fewer fins after `calm_lines` (93 to 27 m2) and more at the end of the line (74 places): `stone_kerbs` calls `pavements_step`, which puts a
  pavement down to its road by up to 2.1 m, and next to one that stayed up a new fin stood (77 m2). Now `stone_kerbs` calls `calm_lines.calm_pavements`
  right after it (77 to 33 m2). A repair of heights belongs after the last step that moves them.
- The counter took every steep face from 50 cm2 on, also needles 5 cm high that the stones leave. It counts faces that rise 20 cm or more (`FIN_SEEN`).
- The strips between a pavement and a wall rose by 1 m in Biasca (5652, 40582), where two pavements at different heights share a gap: `fill` leaves out what is steeper than 0.4.

## Stone banks that became pavements (stone_kerbs, 2027-01-01)

- The rule for low walls (`low_kerbs.find`) looks at the height over the paving beside the outline. A bank of stone under a mountain road starts at the
  height of the road and goes down 6 m: where it has paving beside it, it is low. In ti_2_4 2,400 m2 of such slopes became asphalt pavements
  hanging down the hill. A top wider than 0.75 m with more than a quarter of it steeper than 35 % stays a wall now (2,400 to 40 m2). Lugano and Biasca
  have hardly any, so a round has to be tried on a mountain zone too.
- Found by running `ground_check.py` at the very end of the line: the one in the swap measures right after `clean_ground`, before `stone_kerbs`.
- The same step gives a low raised square an even top. The old one went up and down with the ground, so the humps of the earth stood on the new one:
  290 m2 in ti_0_m1, most of it on the car park at 3633, -672. `stone_kerbs.ground_under` takes that earth away, at most 0.7 m, now 1 m2 is left.

## Slabs, rows along the kerb, gutters (walk_slabs, 2027-01-01)

michi's two pictures of Viale Cattaneo in Lugano (level 6797, 1678; how it is, how it should be) and the pin "goofy ass texture" on the same pavement.

- "Odd bands with points" had two causes of our own: the pavement picture had a trench 6 m apart in it, and its coordinates turned in steps of
  15 degrees, each step cut along the triangles of the mesh. Now every piece of pavement is divided among the straight runs of its kerb, cut on the
  mitre, and the picture runs along that kerb. A picture that repeats must have nothing in it that the eye can count.
- The smeared dark grey at the pin was the plain pavement asphalt seen close, beside yard asphalt and the wide top of a ring wall: three materials on
  one plane. Strips of yard and wide flat wall tops beside a pavement now go over to it. Whether a strip is in the centre is decided by the pavement
  beside it as well: measured alone, a strip at the edge of Parco Ciani has too few houses round it (0.83, limit 0.85) and stayed asphalt.
- Brown earth ran along the granite kerbs as along a field. Within 0.75 m of a kerb stone the band is a dark gutter (`mp_wear_gutter`). Only the corners
  of the stones were looked at first and gutter and earth alternated: take points every 0.3 m along the edges.
- Wear of a yard stays on the map when the yard becomes pavement; it is taken away with it.
- The first slab picture (strong differences from slab to slab) looked like wood in the plan view. Stone differs little: 3 % in light.
- Time: faces compared with all others took more than 10 minutes in Lugano; only the faces within the bounds of the shape are needed (400 s now).
  Together with a Godot render it runs out of memory on 16 GB.
- In the game the names of global uniforms (`wet`) can't be used for locals. `res://tests/shaders_test.tscn` shows it in seconds: run it after every
  change of a shader, before a pack is rendered.
- The first repair for the strip at the park gave the whole piece of pavement to the asphalt: the added yards (the paths of Parco Ciani, 28,000 m2) counted in
  the mean of the houses. Only the pavement itself decides, and a yard of few houses goes with the slabs up to 400 m2. Look at the plan view
  (materials with their pictures) after every change of a limit: the counts in the report looked fine.
- A pack of one zone for a folder with all zones: its `textures_0.pck` holds texture ARRAYS with the layers of that zone only and would replace the full
  ones. Leave out the files `layer_*` and what the old pack has, and call it `textures_1.pck`.
- Still there: the squares' paving (`mp_piazza_lastre`) keeps the ragged edge it was drawn with, and wide yards (car parks, the paths of a park) stay
  asphalt: a piece of such a path is left between the slabs and the square at level 6797, 1664.
- `build_pack.gd` keeps what it has converted before and writes only the rest: a new empty output folder beside the old project gave a pack without 56,886
  files (materials, textures). The game then says "Cannot open file ... .res". Clean the project's `zones/<zone>` too, or use the pack of the workflow.
- White kerbs in the trial pack: on a finished level `zone_names` has given `mp_kerb_stone` and `mp_walk_asphalt` a name with a hash. A step that draws
  such shapes again writes the plain names and has to DEFINE them again too (`defs.update(stone_kerbs.materials())`), then `zone_names` runs. The pack made
  in the container looked right only because its older base still had the plain names. `level_check.py` says "material ... is not defined":
  run it after a new step on a finished zone; the trial workflow stops now when the package has `unknown_materials`.
- Look at the very package that goes to the PC, not at one made like it: this fault and the missing files above were only seen there.

## Asphalt in the game's shader: tone, grain, cracks, leaves (1.1.2027)

- `godot/game/tests/road_patch.tscn` draws 8 m of road with line, gutter, kerb and slabs in 15 seconds (a city view takes 6 to 8 minutes). Work on
  `detail.gdshaderinc` there, and look at the city once at the end.
- The stones of the relief (5 to 10 mm) are finer than a pixel from 6 m on and fade to an even grey: what reads as "fine grain" on michi's wished
  pictures is a grain of two or three pixels at any distance. `asphalt_add` lays the same picture larger as the pixel grows.
- Cracks as the line where a picture's clouds cross a value: twice wrong. Small octaves added to the height break the line up into islands (move
  the PLACE instead). And an 8-bit picture 24 m wide jumps by one step every 10 cm: the line falls into crumbs near by. The height has
  to be worked out (`hills`), then its slope is exact too.
- A grid along the axes shows as rows of leaves along a straight kerb: it is turned by the triangle 3, 4, 5, which still closes after 384 m.
- An output folder that does not exist costs the whole render (`save_png` only prints an error): `mkdir -p` first. And `done; wait` after a piped
  while loop does not wait for its downloads: the game started on half a pack.

## Lawns, double kerbs, setts, slits (lawn_kerbs, false_kerbs, sett_edges, paving_gaps, 2027-01-02)

- **The broad brown strip along roads was a fault of the game's shader, not of the map.** The bands of earth (`mp_wear_edge`, `mp_wear_gutter`) go across
  from u = k to k + 1, and k is -6 to -1 for a fifth (ti_1_m1) to a third (ti_0_m1) of their area. BeamNG repeats the picture and sees no difference;
  `edge_add` took every u below 0 as the broken edge and filled all 55 cm with earth. The shader takes `fract(uv.x)` now. A texture coordinate that
  a shader reads as a number: look at its range in a whole zone first, not at one place.
- **Paint under a stone is no proof that the stone is wrong.** The first rule of false_kerbs cut every low-wall stone with an edge line under it and took 39
  right kerbs in ti_0_m1 and 55 in Lugano: there the light concrete edge had been read as a line. Only a stone round a narrow lens of asphalt with the line in it goes:
  one place in ti_0_m1 (michi's), one in ti_1_0.
- **One question for all lines.** raise_ground asked `on_faces` once per run of kerb and took most of an hour; one call for all points takes seconds. The same
  with `area_of` inside a comprehension in sett_edges (324 s, then 38 s) and with the union of all asphalt near setts: small unions round each meeting place.
- **A piece dropped for its size is a hole in the road.** `low_kerbs.polygons` leaves out what is under 0.05 m2; when faces are cut, every piece has to stay.
- Slits between yards: the first version took heights from walls too, and every slit beside a wall looked like a step of a metre (510 closed of 1,208).
- Setts in the game repeated every metre (the picture holds the photo twice). Rows of stones have nearly the same height in the picture, so every row of the map
  takes any row of it, moved along at random (`stones_uv`): no blending, no ghost stones, one read of each picture.
- The place in Melide of michi's picture is level (6225, -3918), coming from the east towards the roundabout at (6190, -3920); the first guess, the roundabout at
  (6375, -4010), was wrong. Ask for the street name on the picture's map before drawing anything.
- A new part of a step tried alone (`fills` on a finished level) says nothing about the line that calls it: walk_slabs stopped there in every zone with 2b7ddd36
  (the middles of the faces handed over, not the faces), and the unit tests passed. Run the whole step on one small zone (Melide, 64 s) before pushing.
- lawn_kerbs was killed for memory in Lugano (more than 15 GB): a list of all roofs within 50 m of every edge of a road. A raster of 5 m gives the same answer, and
  only the faces near the edges asked about are kept: 8.9 GB (Melide 2.5 GB, 2,249 runs of stone against 2,235). Try a new step in ti_1_0 too, the largest zone.
- **Kerb stones as black and white specks (Melide, 2027-01-02).** The picture in the package was right, the texture coordinates were not: low_kerbs takes the distance
  to the outline as v, and a narrow top has all its corners on the outline, so one row of the picture was drawn over the whole width (65 % of the area of all tops in
  Melide, 46 % in Lugano, the new lawn kerbs as well); faces deeper than 0.3 m were drawn out to their foot (82 % and 72 %). Some metres off such streaks are a pattern
  of pixels, which looks like a fault of the picture: **look at it from 2 m first**. `kerb_grain.py` (end of lawn_kerbs, all zones, 4 to 13 s) lays them anew by strips of
  triangles; left over: 5 % and 3 % of the tops, under 0.5 % of the faces, triangles more than half a metre wide. First try, sides of the strip by the two points of the outline that lie
  farthest apart: wrong for walls that bend or fork (28 % left).
- **Triangles of grass on the asphalt in front of the new lawn kerbs (Melide, 2027-01-02).** The ground has a corner every metre; one raised 6 cm behind the front of the stone
  pulls the ground up over the road for a third of a metre. 15 % of the places 3 to 50 cm in front of the stones had it; only the picture showed it, no count did. `spill()` lowers
  such corners again: 0.02 %, and the lawn starts 7 cm (median) under the road behind the stone instead of 1. After a change of the ground measure it between its corners too, with `Terrain.at`.
- **Two more faults at the ends of low walls (2027-01-02).** Melide, supermarket: the survey has the edge of the pavement as a low wall too, so a wedge of stone lay over the kerb.
  `false_kerbs.doubled` takes out low walls that lie partly on a pavement, otherwise over road, not more than 0.12 m above it (10 in Melide, 1 in Magliaso). A wall wholly on a pavement or partly over a lawn stays.
  Hill road to Pura: where the false second kerb ended, the stone jumped from 0.85 m to 0.3 m; `split` lets it get narrow by 0.15 m in a metre. Look at both ends of what a rule cuts.
- Open: a border between asphalt and setts stays as it was in a shape that has only one of the two materials (`no_model` in the report of sett_edges: 31 shapes in
  Lugano, 2 in Melide, 3 in ti_m3_9); a mesh can only be given a material it has (level_shapes.mended).
