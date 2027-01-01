# Hand-over: the new houses and the clean ground in the zones (2026-12-31)

For the next round of the Ticino zones (one set for BeamNG and Godot). The code is on `claude/project-thread-hts1yj`; nothing here starts a workflow by itself.

| Step | What | Where it runs |
|---|---|---|
| `house_looks` | generated houses: photo surfaces, calmer colours, rafters, windows | `swap_buildings.py`, after `dirt_roads` (every step that makes, cuts or looks at houses), before `shared_edits` and `textures_dds`; once on a level, a second run stops the swap |
| `calm_lines` | tops of walls, fins in pavements, edges of yards, ground at fronts and at free edges (docs/lezioni/muri.md, terreno.md, strade_e_cordoli.md) | `swap_buildings.py`, after `house_looks`, before `low_tubes`; before the measure of the ground, so a zone that gets its old ground back keeps this one |
| `low_tubes` | railway tubes whose mound buried a street or a square: the tube is pressed under the old ground, the mound goes | `swap_buildings.py`, after `house_looks`, before `clean_ground`; again without harm |
| `clean_ground` | the ground out of roads, tracks, roofs and hand-made floors, no teeth of ground before walls, no lone spikes; only lowered, plants with it | `swap_buildings.py`, after `low_tubes` (every step that moves a road, the ground or a house), before `shared_edits` (michi's edits lie on the final ground); again without harm |

- **A zone whose ground got worse**: the swap measures the ground before and after `low_tubes` and `clean_ground` (`ground_check.py`: m2 of ground over asphalt,
  tracks, pavements, rails, roofs and hand-made floors, m of wall feet in the air, lone spikes). When it got worse on balance the old `theTerrain.ter`,
  `forest/` and `art/shapes/tunnels/` come back, and the run says `::warning::<zone>: the ground got worse in: ...; the old ground stays` (also in its
  summary). The measures and the twelve worst places of each kind are in `swap_ground.json` beside the `--report` file, the line `swap: ground before ...
  after ...` and the worst three in the log. Everything else of the swap stays.
- Time of the two on four workers: 2 to 8 minutes a zone, steep ones longest.
- Lines: every `ti_` line of `beamng/swap/all_lines.txt` holds `,house_looks,calm_lines,low_tubes,clean_ground`; the Malcantone line has none (michi keeps its look). `beamng/swap/list.txt` is
  not changed: copy the whole lines when the round starts. A zone built whole after the merge has the three steps already and
  needs a line without them (`house_looks` stops the swap there).
- `finish_guard.STEPS`, `zone_steps.ZONE_ONLY` and `build_level.FINISH` know the three steps, so a full build runs them too (without the measure).
- After the swap: slices of **all** zones and the base (`ticino_all.yml`): the base holds the materials and the far houses' colours (`farbld.py`).
- Then the Godot packages: `godot/export/zones.txt` with `from: ticino-completo` and `all`, `far`.
- All three steps together, final versions, on ti_1_5 (Biasca, zone of the swap of 31.12 with the road lines): `level_check` without a fault, ground over asphalt
  4,167 -> 0, earth roads 4,272 -> 0, rails 16,850 -> 0, roofs 1,417 -> 153, spikes 287 -> 78, wall feet in the air 9,925 -> 10,021 m. The slice and the Godot
  package came out right (licences, collision, things counted). `house_looks` alone takes 1 minute there and about 4 in Lugano.
- An earlier version of the steps ran with the whole line of the list on ti_1_7 (v39 zone), as the workflow does.
- Draw calls in the Godot game, same views, old against new: Lugano (Breganzona) 3-7 % more, with the parts made in Blender.
- Tests: 1,490 of the pipeline passed on this branch.
- Not looked at yet: BeamNG itself, FPS.

## The ground, zone by zone (31.12.2026)

m2 of ground over asphalt / earth roads / rails / roofs, before -> after, on the zones of the drafts `ticino-zones-swap` and v39:

| Zone | Asphalt | Earth roads | Rails | Roofs |
|---|---|---|---|---|
| ti_1_0 Lugano (built 31.12, with Via Zurigo) | 13,638 -> 0 | 5,914 -> 0 | 12,680 -> 0 | 20,393 -> 2,882 |
| ti_1_3 Bellinzona | 6,254 -> 0 | 3,724 -> 0 | 6,079 -> 69 | 4,478 -> 144 |
| ti_m1_2 Locarno | 17,215 -> 0 | 7,475 -> 0 | 7,943 -> 0 | 18,081 -> 1,456 |
| ti_1_2 Magadino plain | 14,013 -> 0 | 6,736 -> 0 | 24,771 -> 83 | 6,934 -> 342 |
| ti_1_m3 Mendrisio, Chiasso | 2,860 -> 0 | 2,209 -> 0 | 38,236 -> 0 | 3,326 -> 87 |
| ti_0_m1 Morcote | 6,310 -> 0 | 4,330 -> 0 | 1,563 -> 0 | 7,253 -> 672 |
| ti_0_6 Giornico | 11,278 -> 0 | 10,252 -> 0 | 6,365 -> 526 (then fixed) | 1,328 -> 24 |
| ti_m3_8 Gotthard | 1,604 -> 0 | 2,467 -> 0 | 249 -> 0 | 1,304 -> 26 |
| ti_m3_9 north of the Gotthard | 3,212 -> 0 | 3,415 -> 0 | 12,362 -> 8 | 1,988 -> 231 |
| ti_1_7 upper Blenio | 2,945 -> 0 | 3,085 -> 0 | none | 347 -> 10 |
| ti_0_3 Verzasca | 3,631 -> 0 | 4,979 -> 0 | none | 2,298 -> 81 |
| ti_m3_5 Val Bavona | 2,085 -> 1 | 2,112 -> 0 | none | 828 -> 25 |

What `godot/export/buried.py` still finds under the ground after the steps are layers of road under other layers (ti_1_7, 4335, 55152: an earth road under the
asphalt); the uppermost surface is free.

### Good places to look at in BeamNG

| Place | Level x, y | What was wrong |
|---|---|---|
| Cadenazzo, railway tunnel | 8726, 18474 | the portal and its two tracks were buried |
| Giornico, railway | -1933, 48012 | grass over the tracks, teeth of ground before the tall walls (-1910, 48057 and -1616, 47757) |
| Chiasso, the yard | ti_1_m3 | 38,000 m2 of ground over the tracks |
| Bellinzona, the tracks | 11888, 22711 | ground over the tracks |
| Bellinzona, under Castelgrande | 11494, 22611 | spikes of rock 18 m high beside the houses |
| Lugano, the square before the cathedral | 6146, 1566 | a hill of rock 2 m high over the funicular |
| Lugano, new building | 8139, 5440 | the roof stood in a heap of earth |

### Still wrong

| Place | Level x, y | What |
|---|---|---|
| Lugano, cathedral | 6142, 1568 | a patch of rock where the paving has a hole beside the funicular |
| Giornico, small house | -1874, 47934 | it stands on a track; its foot hangs a little |
| Lugano, roofs in slopes | 6630, 3510; 8989, 1329 | the ground still over a part of the roof |
| Monte Ceneri | 5950, 17012 | a track 20 m under a hill without a tunnel round it |
| Roofs in steep slopes | Locarno -9371, 17577; Morcote 176, -3235 | the ground still over a part of the roof |
| Feet of houses on slopes | everywhere | they hang over the ground here and there as before: the ground is only lowered, never raised |

## The round of 31.12.2026

Swap run 52955046703 (87 zones in 75 minutes, 5 to 29 minutes each, none failed), then slices and base, run 52967460342 (67 minutes), into the draft `ticino-completo`:
30.5 GB (26.9 before), no new warning in the base log, every material and picture of the new houses in the base. Renders of Giornico before and after looked right; not seen in BeamNG.

- **ti_m1_8 kept its old ground**: spikes 77 -> 96, though asphalt (499 -> 0), earth roads (1,097 -> 0) and roofs (688 -> 55) got better. One worse kind is enough to throw
  the whole ground of a zone away: weigh the kinds against each other before the next round.
- ti_1_8 has 63 m2 of ground left over asphalt (1,763 before).
