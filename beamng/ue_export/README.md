# ue_export: the Malcantone map for Unreal Engine

Exports a built `magliaso_pura` level (the pipeline's output, or the release zips extracted into one folder) into
files that Unreal Engine imports by itself. The editor scripts of the Unreal project
([Grand-Theft-Ticino](https://github.com/wintrymichi/Grand-Theft-Ticino), `Content/Python`) place them.

```
pip install numpy scipy pillow
python -m ue_export <level folder> <out> [--bbox X0 Y0 X1 Y1] [--only terrain,statics,forest,roads,lights,environment,materials,gameplay]
python -m ue_export.testshape <out>/axis_test        # axis and winding check (see below)
```

Run it from `beamng/` (or put `beamng` on `PYTHONPATH`). It needs numpy, scipy and pillow only. The level folder
holds `theTerrain.ter`; for the release, extract both `magliaso_pura_v3.2.zip` and `magliaso_pura_v3.2_skin.zip`
into the same folder. Shapes are read from the compiled `.cdae` files of the release (`cdae_read.py`) or from the
pipeline's `.dae` files.

## Coordinates

Level: metres, x east, y north, z up, right-handed. Unreal: centimetres, z up, left-handed.
`UE = (x * 100, -y * 100, z * 100)`: north is -Y in Unreal and the map is not mirrored. Every position and
rotation in the JSON files is already in Unreal's frame (location in cm, quaternion x y z w, scale). glTF files
are in metres, axes `glTF = (x, z, -y)` (`coords.GLTF_AXES`); Unreal's glTF importer turns them into the frame
above. `testshape.py` writes an asymmetric box to check that on the engine before anything else is imported.

## Output

| file | what |
|---|---|
| `manifest.json` | what was exported, the landscape transform, counts |
| `terrain/heightmap.png` (+ `.r16`) | 16-bit landscape heightmap, row 0 = north, an Unreal size (8161 for the whole map) |
| `terrain/weights/<layer>.png` | one 8-bit weightmap per terrain layer of the level |
| `terrain/landscape.json` | location, scale (x/y 150 cm, z = MAXH * 100 / 512) and the window cut from the 8192 grid |
| `meshes/**.glb` | one glTF per shape file (tile/chunk as in the pipeline), most detailed level only, vertex colours kept |
| `statics.json` | every placed shape: glb, group, collision, materials, transforms |
| `forest.json` | forest items per type: shape, instances `[x, y, z, qx, qy, qz, qw, scale]` |
| `ai_roads.json` | AI roads: nodes `[x, y, z, width]` in cm, drivability, one way, lanes, speed limit |
| `lights.json` | spot and point lights (direction, range, angles, lumen, colour temperature) |
| `environment.json` | water bodies, spawn points, ground cover definitions, sky and time of day |
| `materials.json`, `textures/` | the materials the exported meshes use, with the level's own textures copied |
| `gameplay/*.json` | road graph with lanes, stop/give-way points, radars and the Swiss sanctions, time trials, parking spots, petrol stations, places (`gameplay.py`): read by the game at run time |
| `gameplay/railway.json`, `lake.json`, `grotti.json` | line, stations and crossings of the train; boat courses, landing stages and moorings; places of the grotti (`locallife.py`) |
| `game_assets.json`, `GAME_ASSETS.md` | everything that points to BeamNG's own files and must be replaced |

The terrain is not resampled: 8161 x 8161 vertices of the original 1.5 m grid are cut out (31 vertices less per side
than the level, from the bare hills at the edge), centred on the AI roads. With `--bbox` the smallest Unreal size
that covers the box is cut out around its middle.

## Licence rule

Nothing of BeamNG.drive may go into the Unreal project. Shapes and textures of the game (Italy, East Coast USA,
`/assets/...`) are never converted: they are listed in `game_assets.json` with their placements, so each can be
replaced by a free Fab / Megascans asset (listed in the Unreal project's `CREDITS.md`) or by a texture of the
pipeline. Textures made by the pipeline are the project's own.
