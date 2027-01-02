# Exported package format (version 2)

The contract between `godot/export/` (Python, writes it) and `godot/game/` (reads it). Change it here first and
raise `format` when a reader of the old version would break.

The exporter writes one plain folder per zone. `godot/game/tools/build_pack.gd` (Godot `--headless`) turns that
folder into Godot resources and one `<zone>.pck`. Python never writes Godot files, the game never reads BeamNG files.

```
<zone>/
  manifest.json
  materials.json
  origins.json              {"textures/<file>" or "mesh/<id>.tdm": where it comes from}
  textures/<name>.(png|jpg|webp)
  terrain/<cx>_<cy>.bin
  tiles/<cx>_<cy>.json
  mesh/<mesh id>.tdm
  col/c_<i>_<j>.bin          BeamNG's collision cell files, byte for byte
```

## Axes and positions

- Everything is in **Godot axes, metres**: `godot = (x, z, -y)` of the BeamNG vector, already applied by the exporter to
  positions, vertices and normals. The one exception is `col/`, which stays as BeamNG has it; the game converts it.
- Rotations are the object's local-to-world quaternion `[x, y, z, w]` in Godot axes. From a true local-to-world BeamNG
  quaternion it is `[x, z, -y, w]`. The `q` of the level's tile files is the **conjugate**: undo that first.
- Tile `(cx, cy)` is BeamNG's 384 m tile. Its anchor is its **south-west corner at height 0** (BeamNG z = 0, so y is the
  altitude). In BeamNG coordinates: `origin + 384 * (cx, cy)`, with `origin` from the manifest.
- Every position in a tile file is **relative to its tile's anchor**. x grows east; z is negative going north
  (0 to -384 inside the tile). No global coordinate is stored anywhere: at Airolo it would not fit a float.
- Vertices are relative to their object. A shape whose vertices lie far from its origin must be re-centred by the exporter.

## manifest.json

```json
{"format": 2, "zone": "ti_0_0", "map_version": "...", "commit": "...", "exporter": "...",
 "origin": [-7230.0, -4731.0], "tile_m": 384.0, "square": 1.5, "tile_samples": 256,
 "z0": 150.0, "max_height": 3500.0,
 "layers": [{"name": "Grass", "material": "ter_grass", "ground": "GRASS"}],
 "ground_types": ["default", "ASPHALT"], "col_cell_m": 64.0,
 "tiles": {"12_8": {"terrain": "<sha256>", "objects": "<sha256>", "src": "<sha256>"}},
 "meshes": {"<mesh id>": "<sha256>"}, "materials": "<sha256>", "col": {"c_1_2": "<sha256>"},
 "spawns": [{"name": "Magliaso", "tile": [12, 8], "p": [100.0, 285.0, -40.0], "yaw": 1.57}]}
```

`yaw` is the rotation about +Y in radians; 0 looks along -Z (north). Hashes are of the exported file (`src`: of the
sources that made it).

## terrain/<cx>_<cy>.bin

Little endian: `257 x 257` uint16 heights, then `256 x 256` uint8 layers. Rows from the **south**, west to east in a row.
The 257th row and column repeat the neighbour's first ones, so tiles close without a seam. Where the neighbour is not
in the package, its real samples are still written if the source has them, otherwise the last sample is repeated.
Altitude = `z0 + h / 65535 * max_height`. The layer belongs to the square to the north-east of the sample; 255 = hole.

## tiles/<cx>_<cy>.json

```json
{"objects": [{"id": "...", "mesh": "...", "p": [0, 0, 0], "q": [0, 0, 0, 1], "s": [1, 1, 1],
              "group": "buildings", "radius": 6, "editable": true}],
 "instances": [{"mesh": "...", "group": "forest", "radius": 4, "ids": ["..."],
                "xf": [[x, y, z, qx, qy, qz, qw, scale]]}]}
```

`"solid": true` on an object: it is not in the `col/` cells and collides with its own finest mesh (houses added by an
edit). `"lights"` (street lamps: p, q, range, angle, color, lumens): the pack builder keeps p, color and range for the night.
`q` and `s` may be left out (identity). `radius` is BeamNG's, in tiles. `instances` is for whatever repeats (trees, rails,
lamps): one `MultiMesh` each. `id` is the stable identifier defined by `shared/`.

The group `cover` (verge grass, radius 1, no `ids`) is drawn only to about 60 m and without shadows. `buildings/house_looks` (small parts
of the houses) has no shadows either.

## mesh/<mesh id>.tdm

`"TDM1"`, uint32 length of the JSON header, the header (UTF-8, padded with spaces so that the data starts at a multiple of 4),
then the raw data. Offsets are bytes from the start of the data.

```json
{"lods": [{"end_m": 150.0, "surfaces": [
   {"material": "...", "verts": 1200, "indices": 3600,
    "pos": 0, "normal": 14400, "uv": 28800, "uv2": 38400, "color": null, "index": 48000}]}]}
```

`pos` and `normal` float32 x 3, `uv` and `uv2` float32 x 2, `color` uint8 x 4 (RGBA, sRGB), `index` uint32.
`marks`, only on the walls of houses, uint8 x 4: 0, 0, 8 x (metres over the ground + 4), 8 x metres under the top of the wall; the third
is 0 where it is not known (`export/marks.py`).
`uv2`, `color`, `marks` and `normal` may be null or missing. Finest level first; `end_m` is the distance where the level stops being drawn
(0 = no limit). Triangles are **clockwise seen from outside** (as `ArrayMesh` wants and as `.cdae` has them) and UVs have
V = 0 at the top of the image. The game does not flip anything.

## materials.json

```json
{"<material>": {"color": [1, 1, 1, 1], "albedo": "textures/x.png", "normal": null, "orm": null,
                "roughness": 0.9, "metallic": 0.0, "alpha": "opaque", "cutoff": 0.5, "two_sided": false,
                "vertex_color": false, "uv_scale": [1, 1], "world_m": null, "decal_order": 0,
                "ground": "ASPHALT", "licence": "...", "source": "..."}}
```

`color` is sRGB and multiplies the texture. `alpha` is `opaque`, `scissor` or `blend`. Normal maps are OpenGL (green up).
`world_m` is the size in metres of one repeat when the texture is laid from above in the ground plane (terrain layers).
`decal_order` above 0 is for paint lying on another surface: higher draws over lower. Two
see-through materials that can lie over each other must not have the same number, or their order changes while driving. `licence` and `source` are
required: the pack builder refuses a material without them, or one that comes from the game's folders. The complete check
is `shared/assets/check.py`, which reads `origins.json`.

## col/c_<i>_<j>.bin

Copied as they are (`beamng/ticino/collision.py`: `TCC1`, `TCC2`): centimetres from the 64 m cell's corner, BeamNG axes,
clockwise. The ground type indexes `ground_types`.

## Houses and joined far levels (format 2, `export/join_far.py`)

The last program that touches a package. It gives `uv2` to the houses' meshes and joins the last levels of a tile. Two numbers a vertex, whole numbers in a float32:

- `uv2.x = 65536 * (1 + cell) + cx + 256 * cz`: `cx`, `cz` the middle of the house in the plan, in steps of 1.5 m, modulo 384 m. The same for the wall, the roof and every small
  part of a house: the dissolve between two levels takes its grain from it, so a far house comes and goes whole, without white dots. 65535 in the lower part: no house. `cell`: the
  piece's number in a joined mesh, 0 in all others.
- `uv2.y = ix + 64 * iy + 4096 * iz + 262144 * b`: the middle of the piece in steps of 8 m from (-60, 0, -444) beside the object's place, and `b`, from where on the piece is drawn, in steps
  of 24 m (times the player's "detail"). `b` = 0: not a joined mesh.

The last levels of houses, `house_looks`, road surfaces, pavements and walls go into meshes `gen.far_<tile>_<kind><radius>_<n>`, at most 126 pieces and 60,000 vertices each. The single
mesh keeps its finer levels and loses its last one; it stays an object of its own, with its id and its collision, so breaking a house works as before (the fine levels are there before
the car is). In `tiles/*.json` such an object has `far` (the id of the joined object), `cell` and `mid`; the joined object has `cells` (the pieces).
`manifest.json` has `joined`: a second run does nothing.

In the game: `Levels` drops and brings back the fine levels as before. While no finer level of a piece is on the card, its bit in the joined node's instance uniform `stand_in` is set and
the shader draws the piece from 0 m. The joined node is always visible from 0 m; its pieces are folded away in the vertex shader. Readers of format 1 refuse format 2, the game reads both.

## The far view: `far` in manifest.json

```json
"far": {"ground": {"0": ["12_8"], "2": ["3_2"], "5": ["0_0"]}, "trees": {"0": [], "2": []}, "houses": {"0": [], "2": []}}
```

What is drawn beyond the real tiles. A cell `i_j` of level k covers `2^k x 2^k` tiles from tile `(i, j) * 2^k`; its mesh is
`mesh/far.<kind>.<k>.<i>_<j>.tdm` (one detail level, vertex colours, no collision), relative to the south-west corner at
height 0 of its first tile. A level is split into the next finer one that exists while it is near (`world/far_view.gd`).
Level 0 gives way to the real terrain within 10 tiles, to the real woods within 4 and the real houses within 6. A cell
may be in several packages (the first one mounted is used) or all in one package without `tiles`.

## The packs (`tools/build_pack.gd`, from BUILDER 15)

A mesh has one surface for each way of drawing (opaque, cut out, see-through, paint; one- or two-sided) and not for each material. Shader:
`shaders/world_<alpha>_many[_2s].gdshader`.

- `materials/table.res`: an `ImageTexture` with a row of 5 RGBA pixels for each material. Meta `names`: the material of each row; meta `numbers`: the
  same numbers, 20 a row: linear tint and alpha; roughness, metallic, cutoff, earth on the slopes (0, from the game); places of albedo, normal, orm, kind of surface (-1, the game fills it
  in); uv scale x, y, uses vertex colours, -; linear glow, -.
- A place: -1 no picture, `n` layer n of the 1024 array, `1000 + n` of the 2048 array, 2000 the picture in the surface's own material.
- `CUSTOM0` of a vertex (RGBA8): low and high byte of its row.
- Meta `parts` of an `ArrayMesh`: for each surface `[row, first index, number of indices, ...]`, one material after the other; empty for a surface with a
  material by itself (`free_*`, `tc_*`, `ter_*`, water), which is as it was.
- `res://common/arrays/<id>_<set>.ctexarray`: the arrays all zones share, in the texture packs. Which picture is which layer is in
  `godot/game/tools/layers.json` (`export/layer_list.py`); `<id>` is its hash, so packs of two lists can lie side by side.
- Meta `flat` = true on the node of a road piece in a tile scene: none of it is more than 0.5 m over the ground, so its shadow is not worth a draw. Rare: in central Lugano
  every tile of `roads/surfaces` has roads that stand 2 to 12 m over the ground somewhere (a tenth of the vertices is over 0.5 m).
- The pavements of zones made before the map's step `stone_kerbs` get their asphalt (`godot/game/textures/walk_*.png`) here, as `Surfaces.renew` gives it to older packs.
- BUILDER 17: packages of format 2. Metas of a tile's nodes: `cells` (joined mesh), `joined`, `far`, `cell`, `mid`, `half` (half the size of a joined mesh, added to its end).
