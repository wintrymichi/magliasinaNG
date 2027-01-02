# The cars of Ticino Drive

The models are written, not drawn: each car is a set of curves (plan, shoulder, section, bonnet, cabin, creases) that
make a signed distance field. The kit meshes it, cuts it along the panel gaps, gives every panel a turned-in edge,
lowers the triangles while keeping reflections clean (a baked normal map holds the rest) and adds cabin, lamps, wheels.
Everything is ours: no brand, no copied car, no foreign texture or mesh.

| File | What |
|---|---|
| `compatta.py`, `sportiva.py`, `rally.py` | One car each: its curves, its cuts, its details, its wheels |
| `fuoristrada.py` | The open buggy: tubes, sheets and solids in place of a closed skin, a mud tyre with its lugs, and `Links` |
| `shape.py` | The bodywork as a field, from curves |
| `kit.py` | Panels, gaps, glass, lamps, tyres, rims, brakes, cabin, badge |
| `carlib.py` | Fields to meshes, cutting, simplifying, solids |
| `bake.py`, `materials.py` | Normal maps; the table of materials for Blender and Godot |
| `export.py`, `preview.py` | To `godot/game/car/models`; pictures with Cycles |

Run inside Blender 5.3 (add this folder to `sys.path`): `import export; export.one("compatta"); export.table()`, about
half a minute a car. Then let Godot import: `godot --headless --path godot/game --import`.

Axes as in Godot: x right, y up, -z forward, metres. Wheels at x ±0.77, y 0.32, z ∓1.30, radius 0.32, as in the physics.
A car has about 100,000 triangles with its wheels; Godot makes the coarser levels, and the GPU time is about 0.1 to 0.3 ms (RTX 4070, 1080p).

## The open buggy and its links

`fuoristrada.py` has no skin to cut, so it needs no normal map. Its arms, rods, shafts and dampers are nodes `link_<name>`, drawn once on the right
side between two points a and b; the points and how they follow the wheel go along as the nodes' extras, and `game/car/car_links.gd` hangs them on
both sides between body and wheel. The sizes (`AXLE`, `TRACK`, `R_TYRE`) must be those of `game/garage/fuoristrada.gd`. Colours of its own: `frame`,
`arm`, `cast`, `skid`, `spring`, `accent2`, `letter`. Names on it (Morena, Rampit, Squadra Ceresio) are invented.

## Number plates

`python godot/cars/number_plate.py TI WINTRYMICHI` draws both plates (rear with the shields, front without) into
`game/car/models/number_plate.png`, the one picture all three cars use. Another text or another drawing needs only that
picture, no new export. The shields (Switzerland, Ticino) are drawn by us; `strip(..., False)` leaves them out.
