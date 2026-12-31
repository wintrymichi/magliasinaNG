# The fighter

A single-engine fighter with a delta wing, canards and twin fins, drawn by ourselves for Ticino Drive: no maker, no type, no air force.
The model is our own work and carries no one else's rights. The paint has the word WINTRYMICHI.

It is made by scripts in Blender's Python (`pip install bpy==5.3.1 scipy pillow`, or the same version of Blender with `--background --python`):

| File | What it does |
|---|---|
| `plan.py` | The lines: outlines, sections, hinges, the places of the parts on the painted picture |
| `shapes.py` | Tools: hulls out of sections, cuts, pivots, mirrored parts |
| `jet.py` | Builds all parts: body, canopy, cockpit with pilot and seat, moving surfaces, folding gear with doors, nozzle that opens (a shape key) |
| `materials.py` | The materials, also written to `../game/air/jet_materials.gd` |
| `skin.py` | Paints the picture (colour, roughness and metal, normals: panel lines, rivets, dirt), about 50 s |
| `export.py` | Writes `../game/air/models/jet.glb` and the materials. `python3 export.py /tmp/jet.blend` saves the Blender file too |
| `preview.py` | Pictures with Cycles: `python3 preview.py jet.blend <folder> hero cockpit gear` |

`python3 skin.py && python3 export.py`, then `godot --headless --path godot/game --import`.

Units are metres. In Blender the jet looks along +Y with Z up, in the game along -Z. The ground is at 0 with the springs of the gear unloaded.
Parts keep their names in the game, `JetBody` moves them: `aileron_*`, `flap_*`, `canard_*`, `rudder_*`, `door_*`, `gear_*` with `wheel_*` inside, `nozzle`.

The game's side is in `../game/air/` (see the table in `../game/README.md`).
