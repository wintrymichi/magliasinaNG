# Hand-over: the new houses and the clean ground in the zones (2026-12-31)

For the next round of the Ticino zones (one set for BeamNG and Godot). The code is on `claude/project-thread-hts1yj`; nothing here starts a workflow by itself.

| Step | What | Where it runs |
|---|---|---|
| `house_looks` | generated houses: photo surfaces, calmer colours, rafters, windows | `swap_buildings.py`, after `dirt_roads` (every step that makes, cuts or looks at houses), before `shared_edits` and `textures_dds`; once on a level, a second run stops the swap |
| `low_tubes` | railway tubes whose mound buried a street or a square: the tube is pressed under the old ground, the mound goes | `swap_buildings.py`, after `house_looks`, before `clean_ground`; again without harm |
| `clean_ground` | the ground out of roads, tracks, roofs and hand-made floors, no teeth of ground before walls, no lone spikes; only lowered, plants with it | `swap_buildings.py`, after `low_tubes` (every step that moves a road, the ground or a house), before `shared_edits` (michi's edits lie on the final ground); again without harm |

- **A zone whose ground got worse**: the swap measures the ground before and after `low_tubes` and `clean_ground` (`ground_check.py`: m2 of ground over asphalt,
  tracks, pavements, rails, roofs and hand-made floors, m of wall feet in the air, lone spikes). When it got worse on balance the old `theTerrain.ter`,
  `forest/` and `art/shapes/tunnels/` come back, and the run says `::warning::<zone>: the ground got worse in: ...; the old ground stays` (also in its
  summary). The measures and the twelve worst places of each kind are in `swap_ground.json` beside the `--report` file, the line `swap: ground before ...
  after ...` and the worst three in the log. Everything else of the swap stays.
- Time of the two on four workers: 2 to 8 minutes a zone, steep ones longest.
- Lines: every `ti_` line of `beamng/swap/all_lines.txt` ends with `,house_looks,low_tubes,clean_ground`; the Malcantone line has none (michi keeps its look). `beamng/swap/list.txt` is
  not changed: copy the whole lines when the round starts. A zone built whole after the merge has the step already and needs a line without it.
- `finish_guard.STEPS`, `zone_steps.ZONE_ONLY` and `build_level.FINISH` know the three steps, so a full build runs them too (without the measure).
- After the swap: slices of **all** zones and the base (`ticino_all.yml`): the base holds the materials and the far houses' colours (`farbld.py`).
- Then the Godot packages: `godot/export/zones.txt` with `from: ticino-completo` and `all`, `far`.
- Tried the way the workflow does it on ti_1_7 (v39 zone, whole line, `level_check` without a fault, slice, Godot package): the step took 25 s; in Lugano 74 s.
  Pictures of the village: 6-11 % more draw calls in the same views (4330 to 4812, 5100 to 5400, 5125 to 5433), the new road lines included.
- Not looked at yet: BeamNG itself, FPS.
