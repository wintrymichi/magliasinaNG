# Ticino Drive, the Godot game

A driving game on the Ticino map of this repository. It reads zone packages made from the BeamNG level
(`godot/export/` writes them, [`../FORMAT.md`](../FORMAT.md) is the format); nothing of BeamNG is in here.

**Godot 4.8-stable, pinned.** Forward+, Jolt, GDScript. Move to a 4.8.x fix release when one comes out, on purpose and
after the tests below.

## Use

```
# an exported zone folder -> res://zones/<zone>/ (for the editor) and <out>/<zone>.pck; only what changed is made again
godot --headless --path godot/game --script res://tools/build_pack.gd -- <zone folder> [<out folder>]

# play: the .pck files in a folder `zones` beside the game, in user://zones or given by hand
godot --path godot/game -- --packages=<folder> --spawn=magliaso --diag=1

# a build for Windows (export templates of 4.8-stable installed); put the .pck files in `zones` beside it
godot --headless --path godot/game --export-release Windows <folder>/TicinoDrive.exe
```

It opens on the menu, over the car at the last place; with `--spawn` it goes straight to driving. Esc: menu with the places,
the controls (each can be changed; kept in `user://controls.cfg`), picture, volumes and credits. F3: diagnostics. F11: full screen.

## Parts

| File | What it does |
|---|---|
| `world/world_origin.gd` | Floating origin: positions are a whole tile (384 m) plus a local rest; the scene moves by whole tiles |
| `world/world.gd` | Streaming: workers load and put together, the main thread adds nearest first with a time limit a frame |
| `world/terrain_mesh.gd`, `shaders/terrain.gdshader` | Terrain: six flat grids shared by all tiles, heights from a texture, edges that match the coarser neighbour. Collision: height field, triangles where there are holes |
| `world/col_cell.gd` | Reads BeamNG's collision cells (`TCC1`, `TCC2`), one body per ground type |
| `shaders/world*` | Everything else: our own shaders, because loading `StandardMaterial3D` on threads can hang |
| `car/` | Ray suspension with six rays a wheel, brush tyres with a relaxation length, engine, clutch, gearbox, the model (made in code, CC0) |
| `ui/game_menu.gd` | The menu, at the start and in a pause; mouse, keyboard and gamepad. Its pages are made from the autoloads: `Controls.ACTIONS`, `Settings.OPTIONS`, and `Sound.VOLUMES` and `Graphics.OPTIONS` when there |
| `ui/loading_screen.gd` | At the start and when a place is chosen, never while driving. The 3D picture is off meanwhile |
| `ui/credits.gd` | The credits page. Godot's licence and the font's must stay in it: the boot picture of Godot is replaced by ours |
| `tools/make_logo.py`, `tools/make_contours.py` | Draw `ui/brand/` (sign, icon, boot picture; height lines behind the loading screen) |
| `tools/build_pack.gd` | Exported zone to Godot resources and `.pck`; stops at a material without a licence or from BeamNG |
| `tools/make_synth.py` | A small made-up zone, to work without the map |

## Tests

```
godot --headless --fixed-fps 120 --path godot/game --script res://tests/flat_test.gd                 # the car on a plane
godot --headless --fixed-fps 120 --path godot/game res://tests/drive_test.tscn -- --packages=<f>     # drives by itself
xvfb-run godot --path godot/game res://tests/jump_test.tscn -- --packages=<f>                        # loading never hangs
godot --headless --path godot/game res://tests/menu_test.tscn -- --packages=<f>                      # the menu and the controls
xvfb-run godot --path godot/game res://tests/start_test.tscn -- --packages=<f> --out=<folder>        # start, menu, a place, with pictures
xvfb-run godot --path godot/game res://tests/shots.tscn -- --packages=<f> --spawn=magliaso --tag=x   # pictures
```
