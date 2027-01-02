# The boats

Three motor boats for the lakes of Ticino Drive, drawn by ourselves: no maker, no type. The names on them are ours.

| Boat | File | What it is |
|---|---|---|
| Motoscafo in mogano | `classica.py` | A varnished runabout, inboard engine, rudder and shaft |
| Motoscafo sportivo | `offshore.py` | A fast V-hull with a sterndrive; the hull has the player's colour |
| Barca da pesca | `pesca.py` | An open boat with oars, nets and an outboard |

Made in Blender's Python (`pip install bpy==5.3.1 scipy pillow`, or the same Blender with `--background --python`):

| File | What it does |
|---|---|
| `hull.py` | A hull out of three curves: keel, chine, deck's edge. The same curves are the physics' (`BoatLines`) |
| `kit.py` | Parts: cushions, cleats, wheels, gauges, glass, propellers, ropes, letters (font Inter, SIL OFL, turned into meshes; `apt install fonts-inter`) |
| `materials.py`, `wood.py` | The materials, and the three painted wood pictures |
| `export.py` | Writes `../game/boat/models/*.glb`, `boat_materials.gd`, `boat_lines.gd`. `--blend=<folder>` saves the Blender files too |
| `preview.py` | Pictures with Cycles |
| `moorings.py <folder>` | Writes `../game/boat/moorings.gd`, the places where a boat can start, from the lakes' heights |

Units are metres, the water line of the drawing is at 0. Parts that move keep their names: `wheel`, `drive` (rudder or leg), `prop`, `flag`.

The game's side is `../game/boat/`, see the table in `../game/README.md`.
