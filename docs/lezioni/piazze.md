# The squares (piazze.py)

What it does and which files: the head of `beamng/pipeline/piazze.py` and docs/finish_steps.md. Photos: docs/piazze_foto.md. 2026-12-31.

- **What lies on a square**: the terrain, `roads/surfaces` (asphalt), `roads/markings` (the wear of the asphalt is a shape 10 mm above it, not paint) and
  sometimes the wide flat top of a **wall**: the lid of an underground car park (Piazza del Sole, `mp_wall_stone_top`, up to 22 cm over the ground). The
  paving must go over all of them. The first version looked only at the asphalt and showed the old cobbles through in three quarters of the Piazza del Sole.
- **A paving laid on sampled heights is not over the ground between its corners**: its triangles are flat over 2 m, the ground bulges. `paved()` lays it,
  measures every point again and raises the floor where less than `CLEAR` is left, up to five times. The raster must have the corners of the terrain
  among its points (`grid`), or a ridge between two points looks through; the test has such a ridge.
- **OpenStreetMap's areas are not all squares**: the runway of the old airfield of Ascona is a `highway=footway` area of 10,000 m2. Without a name an area
  must be no strip and have houses round it (`like_a_square`).
- **Forest shapes are `.dae` with `Colmesh-1` and `collision-1` nodes**; `dae2cdae` refuses them ("several objects"): the Godot exporter takes the two
  nodes out first (`read_shape`).
- **A new forest type** goes into `forestTypes` of `beamng/ticino/zones/ticino_plan.json` (only at the end) and into `shapes` of `shared/asset_map.json`
  (`"own": true`), its pictures into `textures` there. Without the second the Godot packs leave the things out with only a count in `skipped`, and
  the pavings go out as a flat grey (seen in the first export).
- The game knows things by words in their names ("tree", "table"): `tree_ring` got a trunk to run into. What a car hits on a square stands in
  `SQUARE` of `godot/game/world/near_solids.gd`.
- render3d draws trees as green balls and the game's own things as stand-ins; `prop_` types with a shape of the level are drawn as they are.
- Two or more render3d at once run out of memory on a zone (15 GB): one at a time.
- Commons answered 429 and "search is too busy" to the second photo search: not worth more runs, the rules do not need a photo of every square.
- Godot in the cloud without `VK_ICD_FILENAMES=/opt/lavapipe/lvp_icd.json` falls back to OpenGL without a word: black sky, black shadows, glowing leaves.
- The real lamps of the Godot game go to the ones nearest the **car**, not the camera (`night_lights.gd`): a night picture with the car elsewhere shows glowing
  lanterns over a black square. Put the car on the square (a spawn there; its `p` must lie inside its own `tile`, or nothing is loaded).
- A trial package showed every house as a blind, flat block: the folder of overrides held the zone's `*.materials.json` (naming `.png` files) in front of the
  base's (`.dds`), without the pictures. A fault of the trial, not of the zones. An override folder gets only the files of its own step.

Cost (31.12.2026): Bellinzona 7 squares, 366 things, 8,900 triangles of paving, 15 s; Locarno 19, 540, 30,000, 62 s; Lugano 51, 1,372, 46,600, 71 s. A thing
has 50 to 1,500 triangles near and 20 to 236 from 60-160 m on. Four sets of pictures, shared by the whole map.

Places to look at in BeamNG (level x, y): Bellinzona Piazza Indipendenza 11447, 22261; station 11896, 22817; Piazza del Sole 11550, 22629; Lugano Piazza della
Riforma 6373, 1444; Piazza Manzoni 6428, 1445; Locarno Piazza Castello -6198, 19355; Piazza Sant'Antonio -6333, 19683; Biasca Piazza Centrale 7087, 41062. What to look for:
the paving under the wheels (no step at its edge, no old asphalt through it), running into a bench, a table, a bollard, a fountain, the lanterns at night.
