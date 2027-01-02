# Traffic and AI

AI roads, lanes, islands, give way, speed, parking.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Islands in the lanes

- Splitter islands stood in the AI lanes (v3.1 visual check, spot 1102: a car set mid lane at the Magliaso
  roundabout exit stood on the island, where the traffic crashed): swissTLM3D draws most roundabout arms and many
  roads with a refuge as ONE line down the middle of the island, the AI road follows it and its two lanes (a quarter
  of the width either side) run along the kerbs or over the island. 85 lane lines crossed 45 of the 124 islands.
  islands.island_lanes (in the islands finish step, which knows the raised islands) splits such a road there into
  two one-way roads, one each side in the middle of the free carriageway, or moves it to the side with room.
  Measured on the released v3.1: 51 lane lines on 23 islands left (mostly the Agno junctions), network pieces and
  dead ends unchanged (34 / 647). Three things it took:
  - _ease must never move a road's end node (np.interp with the end both pinned at 0 and in the measured keys
    took the measured value): the first try cut 19 pieces off the network (pieces 34 -> 53, dead ends +76).
    Check ai_roads.graph_report before/after any change to AI road geometry.
  - two roads meeting end to end in the middle of a long median each converged on their common node: the lanes
    crossed the island in an X. Such ends (exactly two two-way roads, both with an island near) stay open and the
    pieces are joined at the midpoint of their ends.
  - races.route_line chains a named road by "<name>(_g?<n>)*": the pieces past an island are "<name>_i<n>"
    (the way on), "<name>_j<n>" (the other direction, not chained) and "<name>_i<n>_0" (after it); the regex
    now takes _i too. A new piece naming must be checked against every reader of the AI road names.

## How BeamNG 0.40 AI reads the roads

- BeamNG 0.40 vehicle/ai.lua ignores the "yield" signal action (only stop/briefStop/alert are handled). At a
  junction without a signal the AI yields when it turns or when its road has a lower drivability than another
  road there, so give way is a short lower-drivability piece (markings_rules.give_way_drivability).
- DecalRoad `speedLimit` is in m/s; without it the AI guesses the speed from the width (too fast on narrow
  roads). signals.json `sequences` is an object `{}` as in Italy, not a list.
- With autoLanes the game gives a road one lane until 5.4 m wide, so two-way cars meet in the middle: set
  autoLanes false and one lane each way from 4.5 m (ai_roads.lanes).
- info.json country: the game only knows usa/germany/italy/france/japan; anything else weighs no country.
- Welding road ends by snapping to the nearest node made V-shaped zigzags: snap an end only onto the other
  road's end, otherwise insert a node on it (ai_roads.weld, NODE_SNAP 0.5 m).
- Village speed zone from building counts: 60 buildings within 100 m left Magliaso's roundabouts at 80 km/h;
  25 within 150 m matches the signs.
- Roundabout give-way points found on the OSM ways landed on the ring: move them onto the entry road's
  incoming lane (snap_ring_signals), or the game binds them to the ring.

## Traffic lights (traffic_lights.py, 2026-12-22)

- core/trafficSignals.lua keeps instances, controllers and sequences in ONE table by id (elementsById) and throws away the
  second element with a number. The Ticino zones and region_net.merge_signals numbered the sequences from 1 again: every
  sequence was dropped, `getSequence()` gave a controller, all lights fell to `defaultIndex` = red for good. Shown by
  running the game's own Lua outside the game on zone ti_1_0: 242 lights of 242 always red. One count for all three lists.
- Nobody had seen it because the "Map node could not be set" flood was taken for the whole problem. A file that the game
  loads without an error is not a proof: run the game's Lua on it (tests/signals_game.lua has the stand-ins, the game's
  file stays out of the repository: BEAMNG_TRAFFIC_SIGNALS_LUA=<path> python -m pytest beamng/pipeline/tests).
- The game binds an instance to the NEAREST edge in 3D (gated roads too), not to the best aligned one. At a node every
  edge that meets there is equally near: keep the point 0.1 m nearer to its own road than to any other (Graph.alone).
  On a zone without ai_graph (autoJunction on) map.lua still moves nodes and 14 of 174 lights hung on the wrong road; with
  autoJunction false none.
- `getSignalObjects` walks all the TSStatics of the scene again for EVERY instance when no head is linked: a streamed level
  must not leave it to the game (lights.lua hides them during setupSignals).
- The last edge before a junction is often a kink round an island: the direction for poles, stop lines and phases is the
  last 12 m of road, the instance's `dir` is the edge's.
- Cappella Agnuzzo had no lights though OpenStreetMap has them (2027-01-01): an arm ended at the first junction behind the stop point,
  and two islands cut the main road 3 and 5 m from the crossing, so every arm was "too short" and dropped in silence. An arm now goes on
  past a junction less than 15 m away, a split round an island is told by the lanes 12 m on, and a gated side street is opened as a
  whole road. All Ticino: 391 -> 412 arms, 40 -> 18 too short; 3 junctions had no light at all, 17 more lacked an arm. Read
  `approach_too_short` in the report: it is not noise.
- The stop point now goes to the stop bar of the aerial photo (`dati/strisce_orto`), 127 of the 412.
- A second list to check against: two stop bars of the photo that face each other on one road, without a light within 40 m (level
  crossings, STOP signs and customs posts come up too). It named Cappella Agnuzzo before OpenStreetMap was asked.
- All signals, lamps and roads of OpenStreetMap in Ticino: the line `ticino` in `beamng/ticino/osm_look.txt`, then `osm_ticino.py --read`.
- On a finished zone: `swap_buildings.py --steps traffic_lights` (2027-01-01; Lugano 40 s), then `pensilina_lights` by itself. It reads
  `dati/osm_semafori.json.gz`, the signals of all Ticino with the roads within 120 m: a runner has no OpenStreetMap download. What went wrong
  on the first tries on finished copies of ti_1_0 and ti_1_2:
  - the roads round the lights of `semafori_aggiunti.json` were not in that file (OSM has no signal there), so the gated roads were not
    opened and three approaches of Cadenazzo and 15 hand-made lenses lost their light. Run ti_1_2 after every change here: 63 lenses of 63;
  - material names end in a hash there (`plain()`), and a new stop line must be compiled and use the zone's own name of the white paint;
  - with the longer arms two stop points of Cadenazzo moved 7 and 17 m into the turning lanes: their `at` now is where they waited before,
    and the lights added by hand keep the old rule and ignore the bars of the photo, which is older than they are;
  - an arm that begins with a turn out of another road got its head turned towards that road: the 12 m now end at the junction;
  - a stop point on the node of a sharp bend hangs on either edge in the game: it keeps 0.3 m away.
  Four zones have lights outside Ticino's data (ti_3_8, ti_3_9, ti_m1_9, ti_m2_9): the step warns and leaves them alone.
- "Parallel, so together" is wrong for a Y: two streets side by side into one road got green together. Same direction
  counts only side by side on one road (6 m) or one behind the other.
- OSM often has only the signalled CROSSINGS round a junction, not the lights: two or more on different roads make it one.
- `rows = files.get(name) or read_items(...)`: a list emptied on purpose is falsy, the old rows came back from the disk
  (found by the test, not by eye). Ask `name in files`.
- Triangles of a mesh kept by the distance of their MIDDLE lose the long ones beside the point: use the corners too.
- The foot of a pole is the highest of all layers under it (`Place.height`: asphalt, other surfaces, pavements, islands, roundabouts, terrain as the game
  draws it). Asphalt and ground go on under an island: "nearest to the height of the stop point" took the buried one, and islands were not read at all, so
  heads were 0.16 to 0.21 m too low. Checked over ti_0_0 and ti_1_0 (2027-01-01): 19 of 208 heads more than 5 cm off before, 0 of 229 after.
- That check read only `roads/`. Places made by hand bring pavements and platforms of their own (`props/rampe_lugano`, `props/stazione_mendrisio`), thick walls
  have no face near a pole in their middle, and a long wall edge sampled 12 times lets a pole through. With all surfaces read, 33 of 355 released heads in the
  eight zones of the short round were off by more than 5 cm, after the step 0 of 384.

## Traffic as BeamNG.Earth does it (2026-12-30; first nightly the same day)

What: `ticino/traffic_cells.py` (build: `ai/cells/`), `ticino/traffic.lua` (the road map of the ground round the car),
`magliaso/traffico.lua` (the cars, both maps). Studied in BeamNG.Earth 1.11.6 (MIT): docs/TRAFFIC_IMPROVEMENTS.md,
navgraph.lua, speeding.lua, overtake.lua.

- `map.reset(nodes)` takes a ready graph and skips the slow junction search: ~2,200 nodes (central Lugano) in 13 ms with the
  game's map.lua outside the game, against 27 s for all Ticino. Tell the cars (`mapmgr.requestMap()`), keep the SAME node
  table (gameplay_traffic caches it), hold back `NavigationMapChanged`, and come after every foreign `map.reset`.
- After it links are one-sided: `nodes[a].links[b]` OR `nodes[b].links[a]`, look at both. Graphpath has both directions.
- The zones gate what a zone ALONE gives no way back from (ai_graph reconnect): the whole A2, one-way roads whose other half
  is in the next zone. The first network without gated roads was in 38 pieces, the largest 893 km; looked for in the tunnels
  for an hour, the cause was this. `traffic_cells.reopened` takes one-way and fast wide roads back: 2,918 km, largest
  piece 2,540 km. In a level made of zones no gate of a zone is final.
- The bend's radius from a point and its two neighbours is wrong after a simplification (a 90 degree corner between two
  1.5 km straights: no slowing at all). Measure it 12 m along the line on either side.
- Freeroam starts the traffic when the camera is ready, on the empty map: no error, no cars. The choice
  (`freeroam_freeroam.spawningOptionsHelper`) is held until the first map is in and then put back as it was.
- On the Ticino only the terrain is solid everywhere; bridges and tunnels are in the collision cells near the player. Roads
  lie 0.17 m over the terrain (1st to 95th percentile 0.0 to 0.25 m, 23,000 points round Lugano): 0.8 m apart means bridge
  or tunnel (1.45 % of the points). A car that drives to one without collision is put back elsewhere.
- What is filed by squares must be asked for in the neighbours too: a car on the other lane was in the next square and its
  bridge was not found.
- An AI car keeps the junction it drives to and reads its signals without a check: give the new signals with the old entries
  added (`lights.setSignalsLua`), or it stops with "attempt to index a nil value" (Earth's finding).
- First look in the game (michi, 30.12, Lugano, automatic number): "nel traffico non ci sono praticamente macchine". Wrong
  assumption: that the game's automatic number was enough. It is `trafficAmount` of the settings (set by the game to at
  most 7) or, at 0, the cores, at most 10, for the whole ground round the player. Ours (`traffico.lua` setupAuto, both maps): 2 a
  core, 12 to 20, less with little memory; the ones over the game's number are its light models (`Type` proptraffic), they
  come back nearer (`spawnValue` 2), and under 40 fps they go one at a time, out of sight. A number the player chose, a
  mission's, the career's and a BeamMP session's stay. Not measured in the game: what the extra cars cost.
- `gameplay_traffic.toggle` (the key) calls its file's own setupTraffic: wrapping `gameplay_traffic.setupTraffic` alone
  misses it, freeroam, the radial menu and ticino/traffic.lua go through the wrapped one.
- `setActiveAmount(n)` puts to sleep the first cars of its list, in front of the player too: put one out of sight to sleep
  (`setActive(0)`), then lower the number. A car that wakes is where it fell asleep: put it back on a road at once.
- The frame rate limit is `fpsLimitEnabled` / `fpsLimit`: at a limit of 30 a check for "slow game" must not fire.
- Not taken from Earth: the amount of traffic by population (off there too), far head lights at night (possible next).

## Parking

- Parking spots (city.sites.json) can reach over a pavement: a car spawned on a raised kerb jumps. The build keeps the
  pavement flush under them; the nightly patched before that had its 8 spots removed (patch_parking_kerbs.py).

## Vehicles of the mod: skins, plates and patrol cars (2026-12-25, read in the Lua of the game 0.41; not tried in the game yet)
## Vehicles of the mod: skins, plates and patrol cars (2026-12-25, read in the Lua of the game 0.41)

- A `.pc` needs only the parts that differ from the defaults of the model: `slotSystem.lua` fills the other slots with
  their default. Check it by resolving the slots of the short file and of the full one and comparing the two lists.
- The livery uses the second UV set (`diffuseMapUseUV: 1`), which is cut in many islands, several mirrored. Paint it by the
  3D position: rasterise the mesh in UV space, take x, y, z of every texel, decide the colour there; text needs its
  direction flipped on one side. In a preview renderer with no backface culling thin plates show both faces mixed: drop
  the triangles that look away.
- Plate text: `licenseName` of the `.pc` wins; without it, with the setting `useSteamName`, the first car takes the Steam
  name; else `vars.plate.default` of the template. The text is cut at `vars.plate.maxLength` (it was 6 for the bus).
  The template's `font` may be a path; Noto Sans ExtraBold (stock, used by other plates) is there in lower case.
- Patrol cars: `gameplay/police.lua` takes `*.vehGroup.json` in the level's own folder whose name contains "police", only with
  the setting `trafficSmartSelections` (or `autoLoadFromFile`). Without it the game picks by "Config Type": "Police", and cars
  of mods only with `trafficAllowMods`. A level with a group file no longer reads `/vehicleGroups/`; the civil traffic
  then falls back to the generated group, as before.
- An overlay zip for a test must not hold a folder `levels/<name>` of a level whose mod is off: `core/levels.lua` lists every
  folder under `/levels/`, so an empty level would show in the menu.
