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
| 2 | Hairpin on the Magliaso-Pura road | about (-206, -220) | The inner guard rail of the hairpin is hit by the AI car. | Open, cause not looked at. Issue #155. |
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

All of them are in v3.5 too. No issue opened yet: ask michi.

| # | Place | Coordinates | What | State |
|---|---|---|---|---|
| 11 | Edges of the asphalt, whole map | e.g. (-665, 516), (1959, 3024), (2626, 4189) | Small bites in the edge of the road, 0.25 m2 and more: 2,312 of them in a sample of 215 blocks with 426,295 m2 of road. The terrain skin lay over many of them. | Open. An idea: close the outline of the asphalt over gaps up to about 2 m before one_ground. |
| 12 | Woods beside narrow roads | about (-430, 1739), (2183, 2200), (-1537, 1952), (1971, 3026), (1884, 1094) | Far-away tree models (far_*) stand close to the road, some 14,000 within 15 m of a drivable one: seen from near, their crowns are flat and almost black. | Open, cause not looked at. |
| 13 | Magliaso - Pura | near (553, -959) | A thin slab beside the road. | Open. |
| 14 | Magliaso - Pura | near (-148, -173), (-160, -111) | Trunks that come out of the top of a wall; roots in the air at the edge of a cut. | Open. |
| 15 | Steep banks | near (2632, 4193), (807, 4425) | Tufts and bushes that float 0.3-1 m off a very steep bank. | Open. |
| 16 | Yard at the road | near (-2254, 1227) | A piece of kerb stands in the asphalt. | Open. |
| 17 | Log of the game | (whole map) | Material `italy_cobblestone` not found; a warning at 8,192 material slots. | Open. |
| 18 | Lower road that leaves along a wall | (1155, -519) | The dashes of the guide line run under the wall for about 5 m and come out as two rows (new with straight_lines; in v3.5 they lay beside the wall). | Open, small; for the round after v3.6. |
