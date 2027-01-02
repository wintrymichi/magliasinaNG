# Walls

Survey walls, roadside walls, wall holes, gaps and saw-tooth tops.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Holes, gaps and feet

- The game draws one side of a face, so any gap in a mesh is a hole you see through. The roadside walls
  (walls.build_roadside) were only a face and a 1.75 m cap: where a run ended one saw under the cap into the bank
  (issue #76, 2026-10-20). Close every solid: back and end faces (walls.roadside_shut).
- walls.wall_feet_step took "a vertex lower than another at the same x, y" for a foot: where two wall pieces of
  different heights meet, or the two faces of a thin wall touch, it pulled the lower TOP corners to the ground
  (5,831 notches in v3.0). Vertices of `*_top` triangles are never feet. A first fix (measure "wall on a bridge"
  from the highest terrain vertex) raised the notches to 7,986 before that exclusion: after moving vertices,
  check which triangles (top or side) they belong to.
- A road can stand metres over the terrain carved under it: wall feet measured only against the terrain hung over
  the asphalt (slots up to 60 cm). The road surface within 1 m is the ground too (wall_feet_step, FOOT_ROAD).
- Counting holes: an edge of only one triangle over the ground is a hole unless another face closes it. Weld all
  the wall shapes together and look across the edge in its triangle's plane, under a top's edge and behind a
  side's edge (check_level.wall_holes). A test only "15 cm under the edge" counted the edge's own quad as cover.
  Weld by distance (cKDTree pairs), not by rounding to a 5 mm grid: rounding split corners 1 mm apart across a grid
  line. The edge's own triangle is the one with all three of its corners: skipping every triangle that touched one
  end skipped a face doubled along another's side (10 m counted). Not holes, nothing to see: triangles of no width
  (slivers left by the `difference` cuts of wall_footprints), faces back to back, edges lying in other faces (T
  joints). With these the 56 m of the first v3.0.40 nightly were 8.5 m of cm cracks.
- Two walls side by side a few cm apart (the two lines the survey draws for one wall, left unjoined by
  walls.paired_lines; pillar notches) show a dark groove from above that the hole check cannot see (no open edge):
  1,100 gaps, 8.6 km in v3.0 and the first v3.0.40 nightly. walls.wall_gaps_step lays a lid on every gap narrower
  than 25 cm between the tops. Measure the rise across the gap per lid triangle: over the whole gap it skipped the
  walls climbing with the road (4.8 km left). A CDT of the outline joins three corners in a line into a mm-thin
  triangle that stands up as a fin (open edges): flip it with its neighbour (walls._no_slivers). Why paired_lines
  leaves these pairs is not known; one suspect is `ga.intersects(gb)` (lines that touch are never paired). Not
  changed: the AV survey is blocked in the cloud, so it could not be tested.

## Saw-tooth tops

- Wall tops as a saw (2-3 m teeth, 1-2 m V notches; Magliaso-Pura hairpin at 645,-1005 in michi's video, 2026-10-22):
  walls.wall_geometry looked the photo caps (dati/wall_caps.json, measured every 0.5 m on the outlines of their day)
  up by the exact cm key of each vertex. The outlines are now segmented every 1 m and redrawn, so only one vertex
  in two to six matched, and the top jumped between the cap and the LiDAR crest from one vertex to the next. There
  the survey draws one wall as 2-4 lines 0.2-0.5 m apart and the caps disagree (kerb on the road line, 2.5 m on the
  lines behind, bank 4 m higher): taking the nearest cap only moved the teeth. walls.caps_at takes the highest cap
  within the wall's thickness. Never look up per-vertex data by rounded coordinates when the vertices can change.
  Found by a column check on the released zip (top of each xy column vs its mesh neighbours, ±0.6 m).
- The caps_at fix above did NOT reach the Cantonale: there (24 of 58 points with saw tops in the v3.1 screenshots,
  2026-10-25) the walls are the ROADSIDE walls (rwalls_*, walls.build_roadside from dati/roadside_walls.json), not the
  survey walls. roadside_walls.py smooths a run's height over 8 m but takes its foot station by station (where the DTM
  scan finds the steep rise, 0.25 m steps): the foot jumped 0.3 m every 0.5 m, up to 1.5 m, and the top (foot +
  height) with it. walls.roadside_runs smooths foot and plan line, joins runs < RUN_JOIN apart and drops runs under
  RUN_MIN (the 4-7 m stubs). Before fixing a wall, find WHICH builder made it (shape name: rwalls_ / walls_).
  The survey walls took each top rule per vertex (caps or none, near the road or not, paving or ground under a flush
  top): walls.ring_smooth now smooths the final top along the outline (2 m median + 1 m mean); stubs under CUT_MIN_LEN
  left by the drive-free cut are dropped. Neither builder can run in the cloud (no WORK data): both were checked by
  emulation on the released level (build_roadside with the road mesh as road surface reproduced the released rwalls to
  the mm; ring_smooth applied to the top rings of the released DAEs) and render3d before/after.
- v3.6 (2026-12-24): the tops of the joined roadside walls (rwalls_*) still went up and down by half a metre every 5-10 m, one like
  a whale's back (-205,-93): they follow the measured height. A real wall top is a line of a few straight pieces:
  wall_tops.straight_top (in walls.roadside_runs for a build, step wall_tops on a released level; at most 0.43 m from the old
  line). When the height of a wall changes, its texture must go on with the height (level_shapes.texture_goes_on), or the
  stones are stretched.

## Materials and roadside walls without measured files (2026-12-30)

- roadside_walls.py finds the walls the survey does not have from the 0.5 m terrain model alone: 60 degrees, 1.2 m, 8 m
  long. The model smears a wall over about 1 m, so a lower threshold takes steep banks for walls. On ti_0_m1: 2 runs, 66 m.
- The material of a survey wall: the open photos within 1.5 m (dati/street_walls.json), else concrete beside a house
  since 1960 within 25 m, else stone.

## Supporting walls under the edge of a road (under_paving, 2026-12-31)

- With the old wall data gone, every wall within 1.25 m of the paving stood 15 cm over it: on the Magliaso - Pura the supporting
  walls under the guard rail lay over the asphalt and hid the white edge line at 125 of 480 stations (one each 2 m). The survey
  draws these walls inside the road polygon. Now a wall that reaches 0.25 m into the paving, with no ground more than 0.4 m
  higher beside it, keeps its top 2 cm under it: 3 stations left. Only in the corridor of the Cantonale (roadheight).
- Seen only in a render of the finished level. When data is replaced by a rule, compare cross-sections (asphalt, wall top, paint)
  of the old and the new level along the road, not only counts.

## Tops of walls that go up and down (step `calm_lines`, 2026-12-31)

- A wall of the survey took the highest ground within 1.2 m of it. Under a house the survey ground is one flat patch, at the station of Lugano 6 m
  above the street: the wall rose in a wave up the front of the house (5856, 1744). A height for a wall comes from the ground it holds, never from
  under a house.
- `calm_lines.py` repairs it on the finished level: a morphological opening over 7 m takes bumps off the top, then the top may only climb as fast as
  the foot of the wall does. The top only goes down, never under the paving or the house foot it holds.
- The opening also cut the high end of walls that climb with their road: where the outline folds back at the end of a wall it leaves the top alone.
- The foot of a wall on a steep slope has steps of its own. Without smoothing the foot (median 2 m, mean 3 m) the top copies them as saw teeth.
- Walls less than about 0.45 m over the road beside them are kerbs: `stone_kerbs` has them, after this step.
- Lowering the ground behind a lowered wall must stop at the wall: some tops of the survey are a plate over a whole terrace, and the first version sank
  the terrace at 6186, 1396 by 7 m because of it. Only the top within 2 m of the outline counts, and only ground the wall really held.
- The ground of a real terrace (level at 2.5 and 4.5 m beside the wall, no house over it) keeps the top up; the flat patch under a house does not. What
  looks like a dug-out terrace in the heights is often such a house: at 9027, 1326 its flat roof lies at the height of the patch. Ask the shapes first.

## Several walls side by side (`calm_lines.doubles`, 2026-12-31)

- michi circled two or three walls about 1 m apart below the red house at the station of Lugano (5858, 1735), each with a coping of its own. The survey
  has the wall at the road and a second one at the house, partly drawn twice. One 600 m square there had 9 km of walls facing another within 2.5 m; half
  of the length had a path or a stair between them.
- Rule: less than 1.7 m of ground between two walls, no way between them, and the upper one holds neither paving nor level ground over the lower one:
  the one at the road stays and the other goes. A double before a wall that holds a road stays as it is.
- A wall that goes is pressed flat under the ground instead of being cut out, so no open end is left. The ground behind follows the wall that stays.
- What did not work: deciding corner by corner (torn ends and slivers, 6570, 2869); cutting a wall where the other one ends (gaps, 4530, 4915, and a torn
  end, 7892, 2306); making the foot of a wall deeper for a stub before it (smeared texture, 8366, 2083). Now one choice holds for a pair of walls, and a
  wall goes as a whole or not at all (at most 15 % of it, or 5 m, without a wall beside it).
- One turn is not enough where three walls stand side by side: the wall that stayed for the first pair is itself one of the next pair, and a wall whose
  neighbour went has a new calm line. `calm_lines` goes over the walls twice (`TURNS`). Biasca: 83 walls go in the first turn, 8 more in the second, and
  the walls in waves are 790 before, 237 after the first.
- The first trial of the second turn took the last wall too (Biasca 5702, 40442): a wall laid under the ground by the first turn still counted as "the one
  that stays". `buried` leaves such walls out, on both sides of a pair. Better numbers alone (double walls 83, 17, 10) did not show it, a view did.
- Counted with `calm_lines.py --count` before and after calm_lines + clean_ground (2026-12-31), double walls and walls in waves: ti_1_0 1,102 to 7 and
  10,718 to 1,398; ti_1_3 356 to 1 and 2,497 to 230; ti_1_5 83 to 1 and 790 to 73; ti_0_3 38 to 0 and 774 to 71; ti_m4_4 51 to 0 and 183 to 13.
  ground_check says "better" in all of them and in ti_1_m3. For each wall that went another one stands within 2.5 m, but for 1 to 2 % of the points
  (ends of walls). A camera between two walls looks as if both had gone: look at the tops (8285, 5688) before believing it.
- Walls that touch have no stone faces between them: with one of them gone the other is open to look through (4542, 1115). They both stay and get one top.
- One wall can have two outlines (a ring): compare the connected pieces of the tops, not the outlines, or a wall is its own double.

## Notches in the tops, and walls that are not all alike (2027-01-02)

- michi's picture of the road above Caslano (641, -1054): a wall fell into a V 12 m wide. The survey had one single low corner there (325.4 m instead
  of 327.2); our own `calm_lines.calm_ring`, which may only lower a top by 0.30 a metre, had made the V of it. A limiter that only lowers spreads
  each fault of the survey: `fill_ring` fills the notches first (an opening takes the spikes off before, or a spike counts as a shoulder).
- Filled only where the ground does not fall with the notch, and never for a wall whose top is under the ground. Counted over four zones (notches filled,
  left): ti_0_0 581, 26; ti_0_m1 455, 35; ti_1_m1 479, 51; ti_m1_0 38, 0. Right after the filling there are MORE waves (378 to 480 in ti_0_0), for the
  filled top is long and rough: the calm turn that follows takes them (box of 1.2 km in ti_0_m1: 16 to 4).
- `wall_looks`: eight kinds of masonry and concrete, drawn by rules in godot/texgen (src/walls.rs) for both games. The kind is in the material's name;
  a wall keeps its kind in all detail levels because the choice is read from the finest one. Zones without the step get the kind by squares of 96 m in the
  Godot shader, so the same wall can change there; with the step it cannot.
- Stone walls had 3 m of uv to a repeat, concrete ones 4 m. The new pictures are all 4 m: the step rescales the uv, the shader tells the two apart by the name.
- A stone wall turned to concrete kept its slabs on top: the top of the same piece of wall goes with it.
- Moss like big pixels on concrete (2027-01-02): the alpha of `weather.png` has a grain of square cells level with the picture, and a steep smoothstep over it draws each
  cell with a hard edge. `roadwall.gdshaderinc` reads it turned (3-4-5, still a whole number of repeats in a tile), no finer than 2.5 cm, with a softer step, and the
  wall's own grain breaks the edge. Look at a noise picture enlarged without filtering before putting a threshold on it.
- Masonry was 0.84 times its colours, too dark in the shade: now 1.0, on top of the game's brighter shade (06debb79).
- A name that another include already has (`TURN` in detail.gdshaderinc) does not compile, and `--import` does not say so: run walls_look.tscn (13 s) and search its log for
  SHADER ERROR before starting the map.
- look.tscn `--place` needs six numbers (tile x, tile y, x, y, z, yaw): with two the car falls for ever and no picture comes. Without a graphics card add `--reach=120
  --hold=1 --far_trees=0 --far_lone=0 --fill_woods=0 --woods=0 --grass=0 --aa=0`: about 6 minutes instead of more than 10 for the first place.

## The underpass of Grancia (`grancia_portale.py`, 2027-01-02)

- render3d did not draw the group `tunnels` at all, and the picture without the crooked headwall sent the search to the walls. With `render3d.GROUPS` plus
  "tunnels" it shows what the game shows.
- tunnels.py sets a headwall square to its road. Where a road goes askew under a motorway the real slab ends beside the motorway instead, and the headwall
  stands out of the bank as a slab of its own. Here it is mended by hand; other oblique mouths are not searched for yet.
- To cut a tube off at a plane: take out the triangles wholly in front of it and slide the vertices of the others back along the tube's axis into the plane.
  No new vertices, and the prism stays exact.
- With the head gone the floor had gaps and the ground came through the carriageway: lower the ground first, then lay a floor just under the asphalt.
- Free photos: 46 of Panoramax, all from the motorway; none shows the mouth. Shape and size come from SWISSIMAGE and the swisstopo heights.
- **A step that runs on a finished zone must not count on a material being there** (2027-01-02, trial of Lugano and Melide: level_check stopped after an hour). `wall_looks` gave walls
  `mp_wall_concrete_top`; zone_names had taken it out of zones without a concrete wall, and renamed it in the others. `wall_looks.cap` takes the level's own name, or makes the
  definition out of the one for stone. The same fault as white kerbs in `walk_slabs` a day earlier. And a step after `compile_shapes` must leave `.cdae`, not `.dae` (`grancia_portale`).
  Before a step goes into all_lines.txt: run it on a finished zone, then `level_check.py` on that folder (3 minutes).
- **Before a round, try the new steps on the emptiest zones too** (2027-01-02, three of the first 23 zones of the round stopped). Trials on Lugano and Melide had everything a zone can
  have. `wall_looks` read `art/shapes/walls/main.materials.json`, which ti_1_9, ti_m1_m1, ti_m3_1 and ti_m4_3 do not have: no walls. `road_lamps` stopped in `lamps.sample` at a road
  exactly one step (4 m) long: one point, and `np.gradient` needs two (ti_0_2, ti_2_m3; cut roads of OpenStreetMap). Other empty cases: 21 zones without pavements, ti_m3_1 and ti_m5_9
  without AI roads. Take ti_m3_1 (no walls, no AI roads, no pavements): the whole line and `level_check` take minutes on 290 MB.
