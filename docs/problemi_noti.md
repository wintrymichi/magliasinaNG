# Known issues of the map

Problems found in the game. Ask michi before opening a GitHub issue for a new one; #155-#158 were opened for the
open points below on 2026-12-21.
Coordinates are level coordinates (x, y in metres). Moved from the old CLAUDE.md (2026-12-21); the state is what
the notes said then, with later changes from the CHANGELOG where one names the fix. Check in the game before
calling one fixed or still there.

## Found by the AI driving in lane (piano video, v3.0.40, 2026-10-21)

| # | Place | Coordinates | What | State |
|---|---|---|---|---|
| 1 | Pura, edge of the carriageway | about (288, -892) | A street lamp on the edge of the carriageway: the AI car hit it twice. | Open, cause not looked at. v3.4 `props_off_road` moved or dropped 28 lamps (CHANGELOG): this one not checked. Issue #155. |
| 2 | Hairpin on the Magliaso-Pura road | about (-206, -220) | The inner guard rail of the hairpin is hit by the AI car. | Open. Still so in the v3.6 test (2026-12-24): the car stops at (-207, -220). The rail stands 0.3 m beside the edge of the AI road (half width 4.5 m), so a car that uses its whole lane in the bend touches it. Issue #155. |
| 3 | Traffic island in Magliaso village | about (1111, -963) | A post on a traffic island is hit by the AI car. | Open, cause not looked at. Issue #155. |
| 4 | Route spawn_magliaso -> spawn_pura, between AI nodes 10 and 14 | (not recorded) | A junction where the AI road drops 4 m from the lower road to the upper one: the car ends against a wall. | Open. v3.3 `ai_graph` rebuilt the junctions (no more joins between roads at different heights): not checked here. Issue #156. |

## Found in the v3.1 game test (2026-10-24, report beamng/verifica/v3.1/ingame_test_report.md)

| # | Place | Coordinates | What | State |
|---|---|---|---|---|
| 5 | Magliaso-Pura Cantonale: the hairpin and the cut near node 58 above Magliaso | (not recorded) | Saw-tooth wall tops still there after the v3.1 saw-top fix; the renders of the fix did not show them. | Open, causes not yet looked at when found. Later the roadside walls (rwalls_*) were found as the source of the Cantonale saw tops and smoothed (walls.roadside_runs, see docs/lezioni/muri.md); not checked in the game. Issue #157. |
| 6 | 30 island tiles with poles | (whole map) | Missing materials `mp_island_reflector` and `mp_island_beacon`, 30 errors each in beamng.log. No file of the released v3.1 zip names them: the bollards patch removed the beacon and its two materials, and the game used shapes compiled from an EARLIER version (its .cdae cache, kept while it is newer than the .dae; the patched .dae carried the date of the patch run). | Fixed in the pipeline (2026-10-25): the two materials stay defined (islands.materials) and package.py dates every zip entry at packaging time. Before an in-game test of a new zip, clear the level's compiled shapes in the user folder; grep the zip itself for a material name before chasing a NO-MATERIAL in the code. |
| 7 | Via Golf underpass (Caslano - Magliaso) | about (874, -1306) | The deck renders as a flat grey slab with no texture. | Fixed in railway.py (2026-10-25, not built then). v3.4 rebuilt the underpass by hand (`via_golf`, CHANGELOG). |
| 8 | Ponte Tresa bridge, Italian end | (not recorded) | Grass tufts on the asphalt (the bridge was widened in v3.1). | Fixed in terrain.py (2026-10-25, not built then); see docs/lezioni/ponti.md. |
| 9 | Beside strada_cantonale_1 | near (-222, -60) | Large angular wall blocks. | Open, cause not looked at. Issue #158. |
| 10 | Magliaso bridge and the roundabout exit | (783, -1143) | AI traffic (#83): 13 cars queued behind the player's car parked on the Magliaso bridge, then crashed into the island at the roundabout exit, 8 of 12 damaged within 2 minutes. | Has issue #83. The island part was fixed in islands.island_lanes (2026-10-25, see docs/lezioni/traffico_e_ai.md), not tested in the game then. v3.3 `ai_graph` improved the traffic; v3.4 notes: AI traffic still not finished (#83). |

## Found in the v3.6 round (2026-12-24, photos of the first game test), left as they are

All of them but 21 are in v3.5 too. No issue opened yet: ask michi.

| # | Place | Coordinates | What | State |
|---|---|---|---|---|
| 11 | Edges of the asphalt, whole map | e.g. (-665, 516), (1959, 3024), (2626, 4189) | Small bites in the edge of the road, 0.25 m2 and more: 2,312 of them in a sample of 215 blocks with 426,295 m2 of road. The terrain skin lay over many of them. | Fixed in v3.6 (`edge_bites`: 7,000 filled, 4,200 m2; `edge_lips`: a slope before 33 km of upright edge). Left: short dark notches at some wall ends, 126 in 120 blocks. |
| 12 | Woods beside narrow roads | about (-430, 1739), (2183, 2200), (-1537, 1952), (1971, 3026), (1884, 1094) | Far-away tree models (far_*) stand close to the road, some 14,000 within 15 m of a drivable one: seen from near, their crowns are flat and almost black. | Open, cause not looked at. |
| 13 | Magliaso - Pura | near (553, -959) | A thin slab beside the road. | Open. |
| 14 | Magliaso - Pura | near (-148, -173), (-160, -111) | Trunks that come out of the top of a wall; roots in the air at the edge of a cut. | Open. |
| 15 | Steep banks | near (2632, 4193), (807, 4425) | Tufts and bushes that float 0.3-1 m off a very steep bank. | Open. |
| 16 | Yard at the road | near (-2254, 1227) | A piece of kerb stands in the asphalt. | Open. |
| 17 | Log of the game | (whole map) | Material `italy_cobblestone` not found; a warning at 8,192 material slots. | Open. |
| 18 | Asphalt where two pieces of road meet | steps: (25, -676), (689, -1046), (45, 4707), (2232, 5774), (1575, 1146), (3090, 3758); teeth: (3897, 4984), (1408, 6409), (-1426, 1991), (-1372, -1697) | Steps and rows of teeth that `road_steps` leaves because closing them would tilt the road more than they do. Within 3 m of the middle of a driven road: 350 m of steps over 5 cm in 86 places (602 m in 207 before), 1,251 m of teeth over 0.15 in 248 places (3,713 m in 912 before). Most steps are another level beside the road (a ramp, a yard). | Open, small. |
| 19 | Yard under a steep bank | about (1955, 3030) | The asphalt climbs as a point up the bank; a short piece of wall stands alone beside it. In v3.6 the right edge also has dark flaps of asphalt over the grass. | Open. |
| 20 | End of a ramp between walls | about (3488, 5123) | A column with the asphalt's texture, a pale strip and a dark opening at its foot. | Open. |
| 21 | Lane under a retaining wall | (-4467, 1190) | A strip of asphalt at the foot of the wall leans against it like a ramp, 1.5 m high (new in v3.6, `road_steps`; before it lay flat). | Open, small. |
| 22 | Walls that hold up a road, seen from below | e.g. (946, 2488), (-1585, 1930) | Grey patches of asphalt in the face of the wall: the skirt under the edge of the road comes through it. In v3.5 too. | Open. |
| 23 | Side road off the Cantonale after Pura | (-747, 1039) | The right edge of the lane begins 15 cm higher all at once (z 533.82 to 533.97): the right wheels feel it (the test car, 47 km/h). The same in v3.5, to the millimetre: `road_steps` does not close it. After it the side road goes down 1.3 m in 15 m, which is its own slope. | Open, to mend in the next update. |
| 24 | Billboards, whole map | 69 of 74 places | Billboards of `cartelloni` in the way: 12 on the carriageway, the others on pavements, yards or in walls. | Fixed in v3.6.2 (39 moved, 30 left out). The new code of the step is not on main yet: it is on `claude/project-thread-qm6i3u` (at `2302956`) and leans on the Ticino pipeline; start the next patch from the zip of v3.6.2, or a build from main brings the old places back. |
| 25 | Street furniture, whole map | (whole map) | Objects well inside the asphalt: 12 lamps, 6 sign poles, 3 hydrants, 2 mailboxes, a direction sign, a bin. | Open. |
| 26 | Ticino, Airolo in front of the station (anywhere after a jump) | about (-21130, 59235), Ticino level | A player's picture (2026-12-27): no ground beside the road, the houses hang on their feet. Cause: a Ticino server program older than 2026-12-21 beside the present map; the window of terrain is made before its blocks are there (docs/lezioni/ticino.md, "No ground at Airolo"). | Fixed in the mod on `claude/project-thread-xtou8u` (simulation only), for the update after version 2. Until then: install the Ticino again with the launcher (zones in mods, no server). |
| 27 | Gravel road beside a paved one, Malcantone | about (-4558, 1936) | In renders a row of dark triangles, about 1 m, lies on the carriageway along some 20 m. Already there before `dirt_roads`; its cause was not found. | Open, not looked at in the game. |
| 28 | Dirt roads that meet, whole map | e.g. (-884, 1141), above Pura | Ridges up to 1 m, small holes, points of earth in the asphalt, dirt roads over half the lane of a paved one (in v3.6.3 too). | Mended by `dirt_joints` (in the step dirt_roads) for the next build, seen in renders only. On banks over 38 degrees ridges stay. |
| 29 | Ticino, side roads that begin at the end of a bridge | (3153, -4355), (4156, 59892), (-11661, 21385), (-22633, 72467), (-3628, 49496) | The deck of the bridge stands 0.4-0.9 m above the side road and covers about half of its mouth, a ledge with a stone side, at the first and the last with the parapet on it; at the last one, a gravel road in the woods, nearly the whole width. Seen in renders (2026-12-29). | Mended in the code (2026-12-29, step `mouth_ramps`, renders and measures only, not seen in the game); in the map with the first nightly whose swap lines have it. |
| 30 | Ticino, corners of a higher road or path | (-22246, 23400), (19980, 19391), (21527, 24628) | The corner reaches 1-3 m into the lane below, with its stone side; the middle of the road is free. Seen in renders (2026-12-29). | Open, small. |
| 31 | Lugano, Paradiso, the ramp towards the motorway | (5490, -87) | The deck hung 2.5 m over the lane that goes down beside it, with a square front, and had no parapet for 13 m (a player's picture, supervince07). | Step `lugano_corsie`. Mended in the code (2026-12-29, renders and measures only, not seen in the game); in the map with the first Ticino nightly after version 4 whose swap line has the steps. |
| 32 | Lugano, Piazza Indipendenza | (6676, 1658) | A wall of the survey, 0.15-0.25 m high, ran 15 m into the crossing (same player). Two thinner ends of walls of the same kind stood in lanes at (4226, 2714) and (5136, 2894). | Step `lugano_corsie`. Mended in the code (2026-12-29, renders and measures only, not seen in the game); in the map with the first Ticino nightly after version 4 whose swap line has the steps. |
| 33 | Lugano, lights of Paradiso | (5757, 117) | A pit up to 2.5 m wide and 1.4 m deep between the carriageway and the paving over the closed ramp (same player). | Step `rampe_lugano`. Mended in the code (2026-12-29, renders and measures only, not seen in the game); in the map with the first Ticino nightly after version 4 whose swap line has the steps. |
| 34 | Lugano, Riva Caccia by the LAC | about (6176, 915) | A pit of a few metres between the road and the paving over the closed ramp of the car park, beside its wall. Seen in renders (2026-12-29). | Open, off the carriageway. |
| 35 | Lugano, driveway of the Ospedale Civico (Ticino, ti_1_0) | (6406, 3081) to (6421, 3099) | `drive_check` finds four thin uprights across the lane, one every 7.6 m, since the hospital was made by hand (`ospedale_civico`); probably the posts of a canopy or walk. A short wall also at (7008, 1507), road tlm_9709. | Open, cause not looked at. Not in v39, there in the public version 4 too. |
