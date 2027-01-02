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
- **Piazza Castello in Lugano stayed a bare brown slab** (michi's screenshot, 31.12.2026): the step took the slab over its car park (`props/rampe_lugano`)
  for a paving made by hand (30 % of the square) and left it. The slab is a floor now (`RAMPS`), its
  lanes stay free: the first try laid the paving down the ramp and shut the car park, and made waves where the ground is cut down for the storey below. Before calling a place "made by hand", look at what the
  hand-made shape is. Where the terrain is cut open for a ramp (layer 255) and no floor lies, nothing is paved (`no_ground`).
- **Islands and forecourts without a square in OpenStreetMap** (`yards()`): flat tops of walls, pavements and islands at least 6 m wide, 200 m2, at the
  height of a road that runs along 40 % of their edge. Without the last rule Lugano has 377 of them, most of them courts behind houses. They get no fountain
  and no invented cafe, at most four lanterns.
- **Forecourts ended inside houses** (tubs and lamps indoors, seen only in the game's pictures): `piazze_osm.json.gz` holds the OSM houses only near OSM
  squares, so the rule knew no houses elsewhere. `roofed()` takes the houses from the level: what lies more than 2.2 m under a roof is no forecourt. Lugano
  went from 143 forecourts to 70. The counter (`fault_count.py`) takes about two minutes for Lugano, the largest zone, most of it this search.
- **A paving in humps** along the river in Lugano: 25 of those 70 lie on embankments, heaps or steps. `uneven()` leaves a yard alone when a tenth of it is
  steeper than `YARD_SLOPE` (20 %, over 2 m); squares of OpenStreetMap are paved however steep. Look at a yard in the game from eye level inside its polygon.
- Cameras for the game's pictures: take the offset from a thing that is both in the level and in the package. In Lugano the scene was x = level x - 6210,
  z = 1029 - level y (origin tile 35, 15); a guessed offset, 25 m off, showed the inside of houses and looked like a fault of the map.
- Joining 3.4 million faces of walls with shapely took over ten minutes: first the 2 m squares with much flat area, then half metre squares, then
  shapely only on what is left (50 s in Lugano). `samples()` halves a face nine times and drops what is still large: a slab of 300 m2 came out empty and
  whole forecourts were missing without a message; large faces go through `inner()`.
- **Grass tufts on the paving**: the tufts along the roads (`edge_*` in the forest) stay when a square is laid over their place: `weed()`. The grass the
  ground layers grow is no problem, the Godot game leaves it out under every collision face.
- The pavings of a block of 200 m are one shape: each surface costs the card at least 64 KB per buffer.

Cost (31.12.2026): Bellinzona 7 squares, 366 things, 8,900 triangles of paving, 15 s; Locarno 19, 540, 30,000, 62 s; Lugano 51, 1,372, 46,600, 71 s. A thing
has 50 to 1,500 triangles near and 20 to 236 from 60-160 m on. Four sets of pictures, shared by the whole map.
With the forecourts and without the tufts (evening of 31.12.2026): Lugano 96 places, 1,761 things, 329 lanterns, 87,200 triangles of paving, about 4 minutes.

Places to look at in BeamNG (level x, y): Bellinzona Piazza Indipendenza 11447, 22261; station 11896, 22817; Piazza del Sole 11550, 22629; Lugano Piazza della
Riforma 6373, 1444; Piazza Manzoni 6428, 1445; Locarno Piazza Castello -6198, 19355; Piazza Sant'Antonio -6333, 19683; Biasca Piazza Centrale 7087, 41062. What to look for:
the paving under the wheels (no step at its edge, no old asphalt through it), running into a bench, a table, a bollard, a fountain, the lanterns at night.

## bare_forecourts rose from 45 to 163 in Lugano: the counter, not the map (2027-01-02)

`walk_slabs` runs after `piazze` and paves pavements and forecourts with slabs in the group roads/sidewalks. `yards()` then finds these wide paved places, and `faults()` knew only the materials of this step
("piazza") as a paving. Of 54 counted in the centre (6000..7600, 1000..2600) 52 had slabs, two were mostly wide wall tops used as terraces by houses, as before. Now slabs over half a place count
as a paving: 0 left there. A step that lays a new kind of surface has to be made known to the counters of the earlier steps.
