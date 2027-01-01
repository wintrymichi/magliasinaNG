# Road markings, signs and street furniture

Bus stop paint, islands, bus shelters, props along the roads, the signs before the motorway entrances.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Bus stop paint (stop_paint)

- The road paint is laid by rules (markings_rules.py, v3.0), not traced: anything the rules do not know is missing
  everywhere. Bus stop paint (yellow zigzags, BUS) was on 17 of 265 Swiss stops. stop_paint.py lays it from the
  orthophoto. The v2 trace had them only in pieces: network_markings' 2x2 opening breaks lines 1-2 cells wide, and
  faded yellow (saturation 26-50 in a 10 cm cell) fails its S>45 test. Measure thin paint against the ground round it
  (median of R+G-2B over 3 m) and join pieces before classifying. A join wider than 3 cells merged the bars of every
  crossing into one blob (156 -> 61 crossings).
- A yellow car, a flower bed and the yellow van of a bus yard read like letters or bars: drop marks with dark cells round
  them (windows, leaves), crossings need 3 parallel bars, and paint must lie on the asphalt faces of roads/surfaces
  (whitelist the materials: the up faces of mp_road_wall are wall tops). Paint "off the road" far east (x > 4000) is
  outside the level's network: OSM covers more than the map.
- The v3.1 stop paint still laid every traced shape it could not name (G9 of the v3.1 visual check, 2026-10-25): BUS
  letters and crosses of a faded bus yard came out as yellow blobs, a star and L shapes (Caslano station), a yellow bus
  front and a motorcyclist's jacket in the lane passed the "mark" test, a sunlit shade edge on a mountain road became a
  5 m yellow bar across the lane, the corners of bay frames passed as zigzags (Ln >= 4 m, low fill: an L has both), and
  the real zigzags were their traced outline widened, a thick wavy band. Now marks are not laid, a zigzag must swing
  left and right 3 times with 1 m legs and is redrawn straight from its centre line, and strips need 2 m and a zigzag
  or crossing within 15 m: 626 pieces laid -> 107 on the v3.1 zip. Look at a traced class over the photo crops
  (overlay of the polygons on luoghi/gialli, kept on claude/project-thread-bpnv3b) before laying it, not only at counts.

## Islands and bus shelters

- islands.py (v3.0) put a short white beacon with a yellow reflector beside every keep-right pole: no island of the
  area has one, the photos show the pole's foot in a black and yellow sleeve (155 poles). Check a street object's look
  against a photo of the area before modelling it from a norm or from memory.
- Bus shelters (bus_shelters.py): "the edge of the asphalt" was found on parking.Ground.S, which holds every paved
  surface (yards, pavements): where a yard joined the road no edge was found and the shelter stood at the AI lane's
  half width + 0.5 m, on the carriageway (6 of the 36 v3.0 shelters, one on a roof). Read the edge on the mp_road_*
  faces only. The shelter (Italy's model) is not in the cloud and render3d draws nothing there: check placements
  by drawing the footprints on the orthophoto crops (luoghi/gialli has 60 m crops of every bus stop). The step took
  33 min because the edge scan asked TriSurface.height one point at a time: one call for the 32 offsets, 5 min.

## Street furniture and props

- street_life kept its props off the carriageway MESH only: 432 props (156 pallets, benches, drums, skips, bags) stood
  inside the AI roads' width where a road crosses a yard, square or junction with no carriageway mesh (the yards are
  `mp_hard_asphalt`, not `mp_road_*`). Site.free now also keeps off the AI road lines (half width + LANE_CLEAR 0.1 m):
  0 left. A clear of 0.5 m threw out half the hydrants, letter boxes and mirrors, which stand on purpose 0.35-0.4 m
  beyond the carriageway edge: measure a new clearance on the roadside props before choosing it.
- props_osm put a bench of OSM on the rock face of a road cut (-3921, 2303; ground 656.4 to 661.9 m within 1 m): no
  slope test. Furniture now skips a footprint (0.8 m round) that rises more than 0.8 m. props_osm runs in the main
  build, so it cannot be rerun on a released level: check it by evaluating `props_osm.steep` on the final ground.
- OSM ways run where the level has no road (Italy, beyond the corridors): a prop placed along an OSM road must
  first check the carriageway mesh is there (87 of 295 junction poles were in fields).
- Billboards (step cartelloni, zone ti_1_0, 2026-12-23): Mapillary's advertisement points also lie in pedestrian squares, and
  the step snaps them to the nearest AI road: four roadside boards stood in Piazza Riforma. `cartelloni.NO_BOARDS` holds the
  squares without boards, per zone; look at the renders of each town square and add a box when one shows up.
- Too many billboards in the towns (1,009 in ti_1_0, 2.2 per km of AI road, the Malcantone v3.5 87 and 0.34): Mapillary has no
  object--billboard here, only object--sign--advertisement, which takes shop signs and posters too, and it triangulates one
  sign more than once; a quarter of Lugano's points even lie on the carriageway. `cartelloni.thin` keeps 20 m between
  boards facing the same way, 10 m between any two and at most 8 spots within 400 m. Recomputed on the built levels:
  ti_1_0 876 -> 371, Malcantone 78 -> 64 boards (the recount has a few boards fewer than the builds: other wall points).
  A minimum distance alone was no answer: the one that thins Lugano enough (60 m) halves the Malcantone's.
- Counting with the `.cdae` of a released level: v3.5 keeps the near houses as `bld_*.cdae` / `*_near.cdae` outside the
  items file (only `_far` and `_col` are items), and materials end in `__<hash>`: a count by item or exact name finds none.

## The lines of the roads laid again (straight_lines, 2026-12-24)

- Why the lines looked crooked: markings_rules lays every AI road piece on its own, along the measured edge of the asphalt
  smoothed over 9 m. Every lay-by, mouth and bump of the asphalt showed in the lines, and they jumped sideways where one
  piece ended and the next began (Bedigliora). straight_lines joins the pieces and lays all lines on curves whose bend
  changes as little as possible.
- Failed: running markings_rules again with better geometry on a released level. ai_graph has cut the AI roads and the
  cantonal layout is patchy: many lines vanished and others changed kind. The step now keeps every decision of the old
  paint (which line, where from, where to) and changes only the place.
- Curves by least squares, mistakes made: too little weight on the asphalt let the curve cut the bends (three lines met in
  a hairpin); an offset curve of an axis with kinks folds inside a hairpin (smooth the axis, take the folds out); with no
  weight on stretches without a measure the curve swung out by up to 127 m there (GAP_PULL); a dirt track laid across the
  asphalt read as a narrow road and pinched both edge lines by 2 m (PIT, seen at 2392, 2445). Overall figures hid the last
  two: compare the new curve with the edge where the old line followed it, and look at the worst places.
- Telling lines from the rest by size: the strokes of ZONE 30 are as wide as a line (a line reaches as far as it is long);
  the guide dashes inside a hairpin are only 0.3 m long and stayed behind as doubles with a least length of 0.35 m.
- A strip that lies near two roads goes to one road as a whole; split by the nearest road it came out in two places.
- NET_SHAPE of markings_net knows .dae only: on a level with .cdae it finds nothing and says nothing.
- The text on the road was ZONE 30; in Ticino it is ZONA 30.
- Second round (three agents looked at about 125 places, the code and the later steps together), faults of the first version:
  the slopes of road_lips (24 degrees, same material as the road) passed as asphalt, so 8.4 km of line lay on them and 500 m
  partly under the asphalt: only faces with a normal z over 0.93 count (FLAT). It showed only on a copy with all the steps.
- At the end of a road its measured edges are those of the road it meets: the centre line swung sideways by up to 2 m. It may
  move little there (centre, astray), and a dash there belongs rather to the other road.
- A stretch where a yard cuts into the road left a gap in the edge line: the line is drawn in there (inside).
- T and Z of STOP and ZONE are as long as they reach by 93 to 95 per cent: a short line needs 97.
- A step that reads the coordinates of one junction must do nothing without roads, and must not fail on a small level.
- The middle edge of a triangle runs along a strip, except in the sliver at the end of a dash (0.05 m of 0.53 m): that sliver
  went to the side road and drew its line 4 m on into the main road. A short dash has the way of its corners together.

## Billboards in the way (cartelloni, 2026-12-25)

- michi: billboards in the middle of the road in the Malcantone too. On v3.6.1, 69 of 74 places were wrong, 12 on the carriageway. `place` kept clear
  only of the AI lines with their nominal width: the asphalt as built is up to 3 m wider, and yards, pavements and paths were never looked at.
- Now every post and panel end needs free ground (2 m from the asphalt, 1.2 m at least), slides up to 28 m along the road, else it is dropped. The step
  is idempotent: run again on a level it moves or drops only the bad boards; `python cartelloni.py --check <root>` lists them.
- Slides of 16 m kept 36 places, 28 m 44. Testing the spots one by one took over 10 min on ti_1_0: drop those on asphalt in one bulk query first.

## Traffic lights newer than OSM (2026-12-25)

- `dati/semafori_aggiunti.json`: signals that OSM lacks, with their source; an entry is ignored once OSM has a signal there. First ones: the four new
  junctions of Cadenazzo (A13, on since August and November 2026; five more follow in 2027 between Contone and Quartino).

## Pedestrian crossings as the aerial photo has them (crossings_photo, zebra_photo, 2026-12-27)

- markings_rules lays a crossing at the OSM node, square to the road and over its whole width. On ti_1_0 the photo moved 329 of them (median 0.26 m, at most
  3.9 m), turned 94 by more than 5 degrees, gave 205 another number of bars and left the islands free. 435 of 519 could be measured; trees, shade and worn paint
  hide the rest, which keep their old paint.
- Method after fsdviz by Denys Vitali (with permission). Tune it on cached photo windows (`strisce_dati.yml`), compare photo | old | new side by side on a random
  sample, then on the added ones.
- First versions that were wrong: bars painted across the island (bars unseen on open asphalt are an island, bars unseen under a tree are not: `gap`, `more`);
  a white line that spans two crossings was cut only at the first; stop lines and the letters of BUS or STOP stayed under a moved crossing.
- False finds came only from nodes tagged unmarked: those are left out. Known leftover: on ti_1_0 one crossing drawn twice by the level kept only half its bars.
- The step moves its own paint: not idempotent. Try it on a fresh `cp -al` copy each time.
- New zones: a line in `beamng/verifica/strisce/misura.txt` (`strisce_misura.yml` measures and merges the data on the branch).

## Jetties, posts and boats of a lake front (shore_scan, shore, 2026-12-27)

- Jetties and mooring posts come from swissSURFACE3D (class 17 is the deck, slim groups of class 1 near a jetty are posts), boats from the aerial photo. The laser was
  tried for boats first: it sees a white hull here and there and took the canopies of pedal boats on the jetties for boats.
- Loose returns over open water were birds and the fountain of the lake: only posts within 10 m of a jetty count.
- Grey pieces of quay looked like boats: a boat must be bright or coloured. Boats on slips stand on dry ground in our level, whose shore lies up to 9 m farther
  out than the real one: they are moved out along their own axis until they float.
- 12 of the 33 jetties were in the level from OpenStreetMap, in the same places: the step leaves out what stands there already.
- perf_view draws only .cdae: a step run by hand on a finished level shows nothing until its .dae is compiled. Try it with `swap_buildings.py --steps shore`.

- **The photo of a scan was black** (2026-12-27): the index of the 10 cm photo covers the Malcantone unless MAGLIASO_ZONE is set, and it is kept in
  DATA from the first zone that asks. Every shore is scanned in its own zone (`shore_scan.zone_of`) with its own MAGLIASO_ROOT.
- **No lake where the water is deep.** The laser gives few class 9 points there, so the water mask had holes and the jetties stood "on land".
  Empty cells joined to seen water are lake (`shore_scan.Water`).
- **Reeds look like posts**: thin loose points in dozens. A crowd of them is no mooring (`CROWD`).
- **Full harbours got fuller.** At Caslano, Ponte Tresa, Morcote and Ascona the hand-made steps have boats already; the measured ones went into the
  gaps, some over the hulls. Within `HARBOUR` (12 m) of a boat of the level nothing is added, and two hulls never overlap (`BUMP`).
- Order: `shore` runs after every hand-made lake front (it looks at what stands there), also in a swap: name both steps in the same line.
- The tests need an environment without MAGLIASO_ZONE: with a zone set about 13 of them fail for no fault of the code.

## The signs before the motorway entrances (entrance_signs, 2026-12-27; renders and tests only, not seen in the game)

Ticino zones only. michi: the signs at the motorway entrances that say where each one leads were missing (`motorway` has the exits
and the 4.01 at the start of the ramp). `beamng/svincoli/extract.py` (workflow `svincoli.yml`) takes the junctions out of OSM,
`entrance_signs.py` works out where every ramp leads (`destination`, else the towns along the motorway), and puts a green board
before the entrance, a pointer at it and signs where a ramp forks, on free ground of the finished level.

- **A road under a bridge.** The height of the road at a point was the asphalt nearest to the ground: at Bellinzona Sud the pointer of
  the road on the bridge stood 6 m lower beside the motorway. `Site.heights` follows the height along the whole path (least jumps);
  never read a single point where roads cross.
- **A sign inside a bank.** The test compared the LOWEST ground under the board with the road: on a cut slope the other end was buried.
  Compare the highest too, and count the ground between the sign and the driver (`Site.hidden`).
- **The destination got lost at a fork.** A way of a ramp without its own `destination` leads where the sign BEFORE the fork says.
  Ramps to a `trunk` count when it has `motorroad=yes` or an A number: San Bernardino is one.
- **Arrows.** A ramp that leaves at under 20 degrees reads as "straight on": the side is that of the road that goes on, not of the
  approach. Two exits of one roundabout never get the same arrow.
- **OSM turn restrictions** (relations) are needed: without them a board stood where the turn is forbidden. A route or destination
  relation is not in a plain way extract, ask for relations explicitly.
- **Names.** Italian OSM writes them in capitals; the signs have the town's own name (Luzern, Chur, not the Italian one), S. Gottardo
  and S. Bernardino short.
- **One sign behind another.** At Melide the pointer stood behind the 4.01 of `motorway`, at Roveredo behind its own neighbour: the
  view was tested from straight in front of the sign, not from the road. Test it from the lane, from 40, 28 and 18 m, over the whole
  width, and keep the views of the signs that stand already free (`Site.before`).
  The pointers go first: they have one place, a board has 200 m of road. A place that nobody sees (Airolo: behind the slope at the
  roundabout) is no place.
- **A ramp for the maintenance.** At the yard of Taverne OSM has ramps with `access=no`, `motor_vehicle=permit`: no sign for them.
- **Signs in a meadow.** Near Como OSM has motorways the level does not: a sign needs asphalt of the level at its ramp.
- **The camera of a check** goes at the height of the road beside the sign and on the side the sign faces: the first round looked at the
  backs, and from under the ground.
- `svincoli.yml` failed at its push because the branch had moved in its three minutes: a workflow that commits must pull and try again.
- No place found is written in the log (`motorway entrance {... "missing": [...]}`). Known: In Tirada (Bellinzona Sud, the road lies
  between walls), Via alla Sguancia (13 m of road), Melide from the south (28 m),
  the pointers at the roundabout of Airolo (its board says both directions).

## The Cantonale like every other road (2026-12-30)

- Lamps, poles, plates, furniture and paint of Magliaso - Pura were placed one by one from measured files, and six steps
  left that road out of their rule. Now no step has an exception for it (lamps, poles, signs_net, markings_rules,
  props_osm). When data of one road go, look for the steps that skip the road because the data were there.

## Lines, arrows, stop lines, teeth and hatching as the aerial photo has them (lines_orto, 2026-12-30)
michi: "non vedi come fanno schifo... prendile da swisstopo". The old paint came from rules on the measured edge of the asphalt: at
the junction of Paradiso arrows and stop lines stood in invented places, on the A2 a lane was missing. Now `lines_survey.py` (workflow
`strisce_orto.yml`, stamp `beamng/verifica/strisce/orto_zone.txt`) reads the 10 cm SWISSIMAGE and writes `dati/strisce_orto/<level>.json.gz`;
the finish step `lines_orto` lays it and keeps the old paint only where the photo sees no asphalt. Parts: `lines_photo` (traces of thin
bright lines), `lines_chain` (chains, smooth curves, dash patterns, double lines), `lines_symbols` (arrows, bars, teeth, hatching).

Two flights (`fuse`):
- The latest photo of the A2 at Lugano shows ROAD WORKS with orange lines. Orange is never laid: there, and under cars and in shade, the
  flight before is read. Dry grass at the edge and red cars looked like works too: orange counts only with grey asphalt round it.
- Taking the older flight wherever the new one is hidden mixed two layouts at junctions. The paint round the spot must agree first (loosely:
  repainted dashes move along the line), and the two photos are aligned to each other (up to 0.4 m).

Lines:
- Points of a trace compared with their curve by index instead of by length along it: every long line was thrown away.
- One pattern forced on a whole line made mixed solid/dashed lines wrong. Continuous runs first, then patterns per stretch; a dash seen whole
  keeps its real ends, the pattern only fills hidden ones.
- In shade the colour of the pixels is noise, asphalt failed the test for grey: average the colour over 0.7 m where it is dark.
- A kerb close by hides a line from a filter with one distance to its sides: two distances (3.1 and 4.6 px) and a case for double lines.
- Kerbs: different ground on the two sides. Guard rails: a dark metre behind, or too close to the edge of the AI road. Not complete.

Symbols:
- A plain dash scores 0.87 against the template of an arrow: an arrow must beat the plain line and show paint at its barbs.
- A give-way tooth is nearly equilateral, its own direction flips by 120 degrees: take it from the row. Railway sleepers look like teeth.
- Turning axes run along stop lines at junctions: the nearest axis alone gives the wrong direction.
- Seams of the photo and noise in the shade look like worn bars: the asphalt on both sides must be the same.

Laying:
- "Hidden, so keep the old paint" left the invented layout behind every parked car. A hidden patch under 25 m follows the new lines round it.
- The longest side of a strip triangle 0.5 x 0.15 m is its diagonal, 17 degrees off the line: a test of direction at cosine 0.96 failed.
- Letters (ZONA 30) are told from bars by outline length over reach; by width the words were wiped.
- Trials: scripts that cache the triangles take 6 s, the step on a level about 110 s.

- Dashes of a steep road (over 0.4 m of climb between two) were dropped as if they lay on another level. Compare the metres asked with the
  metres laid in the report of the step.
- Black shade counted as open asphalt: the old paint went and nothing came. Below a brightness of 40 the photo sees nothing.

More on the reading (second swarm, 2026-12-30):
- Edge lines beside grass and walls were mostly missed (444 of 1,107 m in a box of Magliaso): they are followed along each side of the road.
- Wide white paint (island tips, chevrons) looked like a van and was covered with the older photo: white at one place in both flights is paint.
- White areas ("nose"): a filter tuned on ten places was half wrong over a whole area. Look at every find on one sheet.
- Words (`lines_words`): fit letter by letter, each with its own width; a whole word as one picture does not match. Only round arrows (15 m),
  all roads would take hours. ZONA 30 stays with the old paint.
- `splu` stops with "Factor is exactly singular" on a line with too few seen points: 17 of 48 zones died of it. A run on two boxes does not
  show such a fault: guard every solver.
- ti_1_9 has road faces only outside of its core: the box came out negative and numpy stopped. Such a zone ends without a file.
- White areas half under an island were laid as shards beside the kerb: a nose needs 85 % of its points on free road.
- A script of a trial called area.py shadows the module `area` of the pipeline when it lies in the same folder as the script that runs.

Third reading (2026-12-30), after a look at 139 places of the second one with the photo beside them (`orto_ritaglio.yml`):
- North of Biasca, in the upper Maggia valley and on the San Bernardino the "10 cm" files hold a photo of 25 cm (`lines_photo.is_soft`: no fine
  detail). Lines look 0.44 m wide instead of 0.25 and every rule on the width threw them away: 0.9 km of lines in ti_1_6, yet 183
  teeth. The step would then have taken the old lines away and laid none. BLUR is taken off the widths. The trial boxes were all in the south:
  try one box of every kind of photo before reading everything, and look at the kilometres per zone.
- `fair` pulled its unseen points towards (0, 0) of the map (the small weight was in the matrix, not on the right side): lane dashes at
  (6500, 39800) strayed by 4 m, near Magliaso by nothing one could see. Numbers of a solver are taken relative to their middle.
- `rims` went over all roads of the level for each of 108 blocks: 4 h 40 of the 5 h 35 of the Malcantone (the limit was 5 h 40). It gets the box
  of the block. numpy with four threads in each of four processes is slower than with one.
- `sane`: a sign gantry over a motorway is no stop line (the lines run on under it), a stop line does not lie along the road, an arrow does not
  stand between two lines 2 m apart.
- `painted` sorted (from, to, None or pattern): two equal pieces stop it (ti_1_4, one zone of 88). Sort by the numbers only.
- The third reading had 2,400 km of paint but 3 of 4 arrows of the north were false: in the 25 cm photo a dash of 6 m correlates with a blurred
  arrow by .87 (.90 at most) and passed the .86 made for the sharp photo; every such arrow also took its dash out of the lane line. In
  that photo an arrow needs .90 and .06 more than the best plain dash of any width (`SURE`, `_as_dash`). The true ones lost by that were
  motorway arrows, 8 m long with a broad head: shape `long`. After a change that lets more through, count every kind per zone against the
  reading before and look at a sample of the kind that grew (arrows 34 -> 410 in ti_1_4), not only at the lines one wanted.
- A helper was called `_bar`, a name the file had 500 lines below: the later one wins without a word. `grep "def name"` first.
- Hatched areas: a long one (29 bars at Agno, 4207, 5012) was thrown away whole, because the bars had to stand at one distance on one straight
  line; on a bend they close up and turn. Areas of 9 bars and more are read in pieces of about 6 (`_hatched`). What was left of them came
  from `filled` as "noses", a bar here and there: odd single bars in the result mean that a reader of whole areas gave up. Bars 0.85 m
  wide have a pass of their own (`broad`). `lines_orto.even_hatch` lays the bars missing between two of an even row (cars, wear).
- `is_soft` was asked for every window of 100 m: 13 % of the windows of Lugano, sharp ones, looked coarse and lost true arrows under the
  stricter rule. The kind of photo is a matter of square kilometres: `lines_survey.kinds` lets the windows round a place vote.
- The fifth reading, with that vote, lost 28 km of true lines on the A2 between Chiasso and the Ceneri: motorway lines measure 0.30-0.37 m,
  over the limit of 0.36 m with much less allowed for a slightly uneven contrast, and only the windows wrongly taken for coarse (0.19 m
  off) had kept them. A fix that removes a wrong correction shows the fault it hid: compare the lengths per zone and look at a sample of
  what was LOST with the photo (`orto_ritaglio.yml`), not only at what is there. `is_line` now takes clear, long, straight ones up to 0.42 m.
  The sixth reading still lacked lines hundreds of metres long: 0.35 m wide with only 70-80 % free road beside them (verge, hard shoulder).
  For lines over 60 m that share now has to be 60 %, not 90 %. A trial box must be 300 m or more: in one of 100 m the chains are cut and
  other lines come and go. Broad dashes came out as two broken lines side by side: `_export` lays one (nobody paints two).
- Some beams of sign gantries, their shadows and bridge joints were still read as lines right across the motorway (about 30 in four zones).
  `lines_orto.across` leaves them out when it lays: they cross a longer line and go on at both sides.
  In 4 of them checked on the photo 3 were a joint or a lamp post, one was true: the white and blue bar at the gate of a 30 zone, now left out too.
- ti_1_2 hung twice on GitHub in the seventh reading (65 min in the sixth), cause not found (a killed pool process would look like this).
  `strisce_orto_raccogli.yml` commits the levels a run has finished; ti_1_2 keeps its sixth reading.
- Known: on the bridge at 7665, -14145 the dashes are read in a trial box but not in the reading of the whole zone.
- Known: the parapet of a motorway bridge can be read as an edge line beyond the hard shoulder (`rims`; 8133, -14121).
- Words: the five worst were false (CHUR in a shadow, PURA on a zebra, NORD on a verge, MANNO on chevrons, BODIO for D'ORO). Not in deep shade,
  not on the coarse photo, not beside yellow bars.

Known gaps: bicycle signs, words outside of the list, some chevrons and very worn bars, the kerb-side end of guide lines at junctions.
- Four zones of the north (ti_m1_6, ti_m2_5, ti_m3_2, ti_m3_8) had no yellow line before `lines_orto`, so no material `mp_road_paint_yellow` either: level_check
  stopped their swap (2026-12-31). The step now writes the material beside the white one. A step that lays a material must see to it that the level has it.

## Invented brands on the billboards (step poster_names, 2026-12-31)

- The parodies of the chains (LIDAL, RAIFFBEISEN ...) keep the colours and a mark like the real one: in a driving view they read as the real
  brand. New names must share neither name, colours nor mark; the test compares them with the real names.
- Posters keep their number and order (29): the boards of finished levels point to the cells of the picture.
- In a finished zone the picture and its material carry a hash (zone_names.py), and the region takes a name once for all zones. A picture changed
  under its old name would show the old one, or the new one, by chance: the step gives picture, material and shapes a new name.

## Invented brands on shops, places by hand and petrol stations (steps sign_names, hand_signs, 2026-12-31)

- `marchi.py` holds every name, colour and mark; `sign_kit.py` draws a sign from it. Modules of places still draw their old parodies of chains
  and `hand_signs` replaces them, so new and finished levels get the same signs. `signs_before.py` keeps the old drawings: they are how a step
  recognises what it may replace. Do not tidy it up. Parodies of small local places stay.
- Recognising an old sign by likeness: bank names on the same ground differ by little (mean difference 1.7 to 3), so a loose limit gave three signs
  the wrong name. The limit is 1.0 now. A small sign in a big picture is near the old AND the new drawing: compare both, take the nearer
  (a second run changed one sign for ever).
- Some places scale their drawings to fit the sheet (Manno 0.96, Via Zurigo 0.92, Airolo): boxes inside a cell must follow the scale.
- The packing of an atlas depends on the ORDER of the cells. New drawings in another order would put every letter in the wrong place on a finished
  level; `_gutters` checks that the white lines between the cells are where they should be and stops otherwise.
- A brand has colour in the vertices too: the canopies of the stations carry it, not only the picture.
- Letters drawn light for a dark fascia vanish on a white one: letters and fascia change together.
- Names that are not chains count too: beers on parasols and hanging signs, tool makers on a fascia, a film maker on a photo shop. "Birra Moretta" on
  the parasols of the lakeside in Lugano was read as the real beer in a picture of the game. One letter changed is not an invented name.

## Blank backs of billboards (2026-12-31)

- A board faces the road its Mapillary point was snapped to. Between two roads (Lugano, 6253, 2098: 4 m above the lower one) the drivers of the
  other road saw a blank sheet: 80 of 332 boards of ti_1_0. Both sides carry a poster there now, in new levels and, by `poster_names`, in finished ones.
- Reading boards back from their shapes must join the two sides again, or a board counts twice (`Spot.back`).
## Lines the survey read that nobody paints (marking_sense, 2026-12-31)

michi's pictures of Lugano: a lane line that runs on past the stop line, a turn arrow half under a lane line, short dashes scattered before a traffic light.
- `marking_sense.tidy` cleans the reading of the photo before `lines_orto` lays it: lines end at the stop line, lines keep off the arrows, of two lines side by
  side one stays, a dash without another in its row goes. Counted over all surveyed zones, before and after: past a stop line 169 and 0, on an arrow
  100 and 0, arrows that cannot be 5 and 0, side by side 2,355 and 0, lone dashes 1,226 and 2. `python marking_sense.py` counts them.
- The large arrow that points at the viewer at Piazza Indipendenza is right: it belongs to the oncoming lane.

## One picture, several places (hand_signs, 2026-12-31)

- `hand_signs` gave the atlas of via_zurigo a new name and only looked in that folder: via_zurigo_sud and via_zurigo_mezzo use the same picture and lost
  it. Found by `level_check` on the finished Lugano. A picture that changes its name takes along the materials of the whole level.

## Signs nobody knew, and no fault counted (hand_signs, 2027-01-01)

- `swap_buildings.yml` and `trial_line.yml` did not install Inter. PIL then drew the old signs with another font, `hand_signs` compared them with the
  ones in the level, called 42 of Lugano's 70 "unknown" and left them; the count looked only at known old signs and said 0. Places made again by a
  swap also got thin letters. Both workflows install the fonts now, the step stops without Inter, and unknown signs are a fault of their own
  (`unknown_hand_signs`). A step that recognises pictures has to count the ones it does not recognise.
- The swap of ti_0_m1 stopped: the lake front of Ponte Tresa takes its shops from OpenStreetMap, the download is only there in a full build and
  `osm.source` gives a zone no other. `hand_signs` passes the extract of the Malcantone (`osm.POIS_PINNED`).
- All 87 finished zones can be read for this in two minutes without downloading them (`zipremote`, `hand_signs.redraw` on the atlases only): do that
  before a round, not after the first zone failed.

## Six zones stopped in the sign steps (round of 2027-01-01)

- The first run of `sign_names` and `hand_signs` over all 87 zones stopped in ti_1_2, ti_1_3, ti_2_m2, ti_2_m3, ti_1_m3 and ti_1_m2, 15-40 minutes
  in. The trials had been on Lugano, ti_0_m1 and a few more, and none of those has one of these cases. Nothing was uploaded: the draft kept the old zone.
- A canopy of `benzinai_auto` without islands is in `facilities.facilities.json` with no pump, and `station_names` took the first pump as its key
  (IndexError). The zones of `facilities.sites.json` are written in the same order: they give the id of such a station.
- `benzinai.refuel` skips a station whose name is already there ("Ene Novazzano" twice): the shape is in the level, the station in no list. Its brand
  now comes from the colours of its fascia, among the brands of the level; none or two that fit are an error.
- `sign_names` refused every .dae. compile_shapes leaves a shape without a triangle as Collada (two in ti_1_m2): only its list of materials is changed
  now, so that it names no sign page that is gone. A .dae with faces is still an error.
- Before a round over all zones: read the lists and the shape names of all 87 from the draft (zipremote, a few MB, five minutes) and run the parts of a
  new step that only read them. It would have found all six before the round.

## Kerbs read as white lines, half crossings, fences on the pavement (street_order, 2027-01-01)

- `lines_orto` read pale granite kerbs as white edge lines in the centre of Lugano: 6 km, in the aerial photo 17 places of 19 are a kerb and no line,
  the other two were an arrow and letters (kept since: a line is under 0.21 m wide, straight and at least 6 m long).
- First wrong rule: every line within 0.45 m of a kerb stone, anywhere (21 km in Lugano, 4.4 km in Biasca, 2.3 km in ti_2_4). In Biasca four places of
  four were REAL edge lines: outside the centres a road has one 0.2 m from its kerb. Only the lines along the slabs of a centre go. Having checked a rule
  in one town says nothing about the villages and the mountain roads: look at the photo of each kind of place before counting a success.
- The height was weighed so weakly that lines on the motorway went because of stones on a bridge: less than 0.5 m apart in height.
- Distance in 3D missed most of them, as the top of the stone is 0.12 m higher: measure on the plan.
- Judging a whole line by its median and its 90 % left the line in michi's picture where it was (31 m, the last part without stones beside it) and found
  less than half of them. It is judged piece by piece now, every 4 m; runs from 5 m on go, rests under 3 m go with them.
- A second run found lines that the first had left: the count (`fault_count`) is made on the finished level, not taken from the step's own report.
- Half a crossing was a car on it in the photo. Bars go on at the same distance up to the other kerb (62 in Lugano, 3 in Biasca).
- A fence of OSM stands where its line was drawn, in the middle of our pavement. In the aerial photo of Parco Ciani it stands on the granite edge of
  the park; there are no bollards there, so none were added.
