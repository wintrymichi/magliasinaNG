# The people of the street

Thirteen stylised figures, made by code in Blender's Python module (`pip install bpy numpy scikit-image`), our own work, no asset of anybody else.

| File | What |
|---|---|
| `sdf.py` | Shapes as distance fields (numpy), turned into a mesh by marching cubes |
| `figure.py` | The skeleton all share (`BONES`), body, arms, hands, weights, and `carve`: field to mesh, then Blender's collapse |
| `face.py`, `wear.py` | Heads, hair, beards, glasses; clothes, hats, shoes and things in the hand |
| `cast.py` | Who wears what: one function a figure, `TALL` their heights |
| `preview.py` | `python3 preview.py ermes,kevin out.png [yaw]`: a Cycles picture |
| `export.py` | `python3 export.py [name ...]`: writes `../game/people/models/<name>.glb`. Its head says what the shader reads at each point |
| `script.py` | What they say. `python3 script.py` writes `../game/people/lines.json` and `docs/npc_script.md`, the sheet for ElevenLabs. New lines go at the END of their list, or recordings change their owner |

A new figure: a function in `cast.py` and its name in `TALL`, in `Person.NAMES` and `Person.TALL` (`../game/people/person.gd`), `WHO` and `LINES` in `script.py`,
`USUAL` and `HABITS` in `../game/people/people.gd`. Then export, `godot --headless --path godot/game --import`, and `tests/people_test`.
