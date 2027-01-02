# The tank's model

Our own design, no real type, no insignia: a main battle tank of 56 t with a long gun, skirts and seven road wheels a side. All of it is made by code in Blender (`bpy`).

```
pip install bpy==5.3.0                    # or Blender's own Python; 4.5 has no wheel for Python 3.13
python3 godot/tank/export.py              # 3 minutes: model, unwrap, bake (Cycles), writes godot/game/tank/models/
python3 godot/tank/export.py --draft --picture=/tmp/tank.png      # 40 s, without the bake, with pictures
```

| File | |
|---|---|
| `parts.py` | Small tools: plates with a bevel, prisms, turned parts, pipes, bolts |
| `tank.py` | The tank. The sizes at its top (`TRACK_X`, `ROAD_Z`, `RING`, `TRUNNION`, `MUZZLE`...) must be the same as in `godot/game/tank/tank_body.gd` |
| `export.py` | Unwrap, bake of hollows (R) and worn edges (G) into `tank_wear.png`, glb |
| `preview.py` | Pictures with Cycles |

Axes in `tank.py` are the game's (x right, y up, forwards -z, metres, 0 on the road). Nodes of the glb: `hull`, `turret`, `gun`, `barrel`, one `road` wheel, `idler`,
`sprocket` and one link (`shoe`), which the game repeats. Camouflage, dust, rain streaks and bare edges come from `game/shaders/tank.gdshader`, not from a picture.
