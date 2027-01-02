# The motorbikes' models

Seven motorbikes of our own design and their rider, built by code in Blender 5 (`pip install bpy`), so there is no other source and no
licence of anybody else. Names and looks are invented; the 350 is after the owner's own bike, without its maker's name or marks.

    python3 godot/bikes/export.py                                        # all models to godot/game/bike/models/*.glb
    python3 godot/bikes/export.py gekko --pictures=<folder> --views=left,right,back,side

| File | What it is |
|---|---|
| `kit.py` | Tools: lofts, tubes, turned parts, plates, bolts, signs cut out of a skin; the table of the materials; export; pictures |
| `parts.py` | What every bike has: fork, wheels, brakes, bars, lamps, swing arm, chain, silencer, instruments |
| `gekko.py` | The 350 |
| `family.py` and a small file each | The others: two nakeds, three sports bikes, a motard |
| `rider.py`, `plate.py` | The rider in pieces for `bike_rider.gd`; the Swiss motorbike plate |

Axes: x right, y forwards, z up, zero on the road under the middle of the wheelbase. The nodes `frame`, `fork`, `slider`, `arm`, `wheel_f`,
`wheel_r` must keep their names and origins: `bike_body.gd` moves them with the physics. Wheelbase, tyre radii and rake are in `bike_spec.gd`
too and must be the same there, and the seat, grips and pegs there say where the rider sits and holds on.
Colours with the names `paint`, `rim` and `base` are set by the game.
