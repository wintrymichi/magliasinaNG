# One map, two games

BeamNG and Godot never copy each other's finished files. Both are made from the published zones of the Ticino level; what
someone changes by hand, in either editor, becomes a small readable file in `shared/edits/`, and both games get it from there.

```
published zone (levels/ticino)  +  shared/edits  ->  sync.py to-beamng  ->  changed files of the level
                                                 ->  sync.py to-godot   ->  godot/export  ->  Godot package
```

Needs Python 3.11 or later and numpy. Tests: `python -m pytest shared/tests` (a made-up zone of 16 tiles, about 4 s, no download).

## The command

```
python shared/sync.py status        --level <map> [--package <pkg>]
python shared/sync.py to-godot      --level <map> --level <base> --package <pkg>
python shared/sync.py to-beamng     --level <map>
python shared/sync.py import-beamng <changed folder> --level <map>
python shared/sync.py from-godot    <draft> --level <map> --package <pkg>
python shared/sync.py resolve       <edit> --keep mine|map --level <map>
python shared/sync.py check         --level <map> --package <pkg>
python shared/sync.py archive       --level <map>
```

`<map>` is a folder with `levels/ticino` in it (an unpacked `ticino_<zone>_1.zip`; the base, `ticino_base_1.zip`, is needed by the
exporter only). `MNG_LEVEL` and `MNG_PACKAGE` can stand for the options. Exit code 0: done; 1: something to decide (a conflict, a
difference); 2: it could not run and wrote nothing. `--dry-run` shows what would change.

- **to-beamng** never writes to the map. The changed files go to `--overlay`; its `levels` folder in BeamNG's user folder wins
  over the zips. `--in-place` changes the folder itself, for a pipeline step on its own copy. New edits are also committed
  to a new branch `edits/<time>`, without touching the working tree, the index or the current branch. Nothing is pushed.
- **to-godot** puts the edits on the map first, compares the hashes of every tile with the package's `sources` and calls
  `godot/export/export_zone.py` only when something differs. When BeamNG later publishes the map with the edits in it, the hashes are the
  same and nothing is exported again.
- **import-beamng** compares a changed level with the published one. The folder is either the streaming level or a zone as the
  pipeline builds it (`levels/<zone>` with `main/`, `forest/`, `theTerrain.ter`), the kind the World Editor opens; then `--base` names the
  same zone before the change.
- **from-godot** turns the draft the editor panel writes (`draft.py` describes it) into edits: names, groups and exact numbers come from
  the map, so that what was not touched keeps its digits. It refuses a draft made on an older map.
- **resolve** decides a conflict: `mine` makes a new edit on the map as it is now, `map` leaves the map. The old edit goes to
  `shared/edits/archive/` either way.
- `--report x.json` writes the result for a program. `--assets` (or `MNG_ASSETS`) is the folder of `shared/assets/make.py`, for the exporter.
- **archive** moves the edits the pipeline has taken over to `shared/edits/archive/`.

## The copy in Ticino-Drive

`python shared/ticino_drive.py <clone>` copies the whole game project (godot/, shared/ and the few files of beamng/ they need) into the repository
`wintrymichi/Ticino-Drive`, without this history. This repository stays the source: change things here, then copy again. `SOURCE.json` there
names the commit; `--check` lists what differs.

## The panel in Godot's editor (`godot/game/addons/magliasinang/`)

Open `godot/game` in Godot 4.8: the panel **MagliasinaNG** is on the right. Fill in its settings once (the map folders, the package, where the
files for BeamNG go, the free assets, a Python with numpy). They stay in `user://magliasinang.cfg`, not in git.

1. Choose a tile and press **Apri**. Every tree, lamp and bench is a node: move, turn, scale, delete (Canc), copy (Ctrl+D) with Godot's own tools,
   undo included. The panel adds what Godot lacks: new things, replacement, a house from a `.glb`, the ground brush, notes.
   The brush leaves the ground under roads and pavements alone (it would come through the asphalt), and a new house that hangs or is buried
   by more than 30 cm is told, when it is selected and before sending.
2. A piece the pipeline made (houses merged by the block, roads, walls) goes back to its place when it is dragged, and the panel says why.
3. **Invia modifiche** lists what changed; *Procedi* saves it in `shared/edits`, writes the files for BeamNG and brings the package up to date.
   **Aggiorna** lists the tiles the map changed; *Procedi* makes them again. **Controlla** compares the two maps and writes nothing.
4. A conflict shows *Mostra le due versioni* (orange: the edit, blue: the map now), *Tieni la mia*, *Tieni la mappa*.

The materials of a new house are given by name: `bld_*` names of the map stay, others are matched (`tetto` and `roof` become `bld_roof_coppi`, `piode`
`bld_roof_piode`, `pietra` `bld_stone`...; the rest `bld_plaster`), and the panel says which.

The opened tile is a scene in `res://zones/<zone>/edit/` (not in git); unsent changes stay in it. `godot/game/tests/panel/` drives the real editor.

## In the pipeline (`beamng/pipeline/shared_edits.py`)

The finish step `shared_edits` puts the edits on a zone at the end of its build, so a new build of the map keeps them. On a zone that is
finished already: `steps=shared_edits` in `beamng/swap/list.txt` (`swap_buildings.yml`), minutes instead of hours, then the slice. The step is
idempotent; an edit that does not fit what the build made is left out with a `::warning`.

## Identifiers (`ids.py`)

`persistentId` is new at every build, so an ID says what a thing is and where it stands.

| ID | What | Can be edited |
|---|---|---|
| `i:<name>@<x cm>,<y cm>` | a tree, lamp, bench, rail (forest type), a shape of the game or a light (scene group / file name) | yes |
| `n:<uuid>` | added by an edit | yes |
| `s:<zone>/<path>` | a piece the pipeline made: many houses, roads or walls in one shape | no |
| `b:<uuid>` | one house, UUID of swissBUILDINGS3D | reserved, see below |

- cm = `floor(v * 100 + 0.5)` of the BeamNG coordinate as a double. Never take it from a Godot `Vector3` (32 bits).
- Equal IDs in a tile: `~2`, `~3` in the order of (z, yaw). ti_0_0 has 519,342 IDs, 908 of them numbered, none twice.
- Something an edit moved keeps its first ID: `z/<zone>/shared_edits.json` in the level (`alias`) says which it was.
- Ground cover (`edge_*`, `skin_*`, 1.6 million clumps in ti_0_0) has no IDs.

**Houses.** The finished level does not say which triangles belong to which house, so a generated house cannot be edited yet. The
pipeline would have to write, for every UUID, the outline, the heights and the EGID (`buildings_mesh.py` knows them), and a last step
would have to find the triangles inside each outline: the steps in between split, thin and rejoin the shapes, so triangle
numbers written early would be wrong at the end.

## An edit

`shared/edits/<zone>/<id>.json`, one change a file (`schema/edit.schema.json`; `edits.check()` also knows the zones and types).

```json
{
 "schema": 1, "id": "<uuid, also the file name>", "zone": "ti_0_0", "tile": [18, 10], "type": "object",
 "target": "i:prop_italy_light_single@2928,-64364",
 "before": {"asset": "prop_italy_light_single", "kind": "tree", "p": [29.28, -643.64, 387.466], "q": [0, 0, 0.9995066, 0.0314108], "s": 1.0},
 "after":  {"asset": "prop_italy_light_single", "kind": "tree", "p": [31.28, -643.14, 387.466], "q": [0, 0, 0.9995066, 0.0314108], "s": 1.0},
 "map_version": "ticino-nightly", "author": "michi", "created": "2026-12-30T19:00:00.000000Z", "origin": "godot"
}
```

- `before: null` adds (target `n:<new uuid>`), `after: null` deletes, another `asset` replaces.
- Numbers are BeamNG's: metres, x east, y north, z up; `q` is the true local-to-world quaternion (not the conjugate of the tile files).
  From Godot, with the tile's corner `(ox, oy) = origin + 384 * tile`: `p = [ox + x, oy - z, y]`, `q = [x, -z, y, w]`.
- `kind` is `tree` for everything in the package's `instances` (also lamps and benches) and `object` for the rest.
- **Lamps.** A street lamp is two things in the level, the post and a light 1.2 m beside it. Write only the post: `to-beamng` finds the
  light and adds it to the edit as `linked`. A new lamp gets a light like the nearest one.
- **New house**: `asset` `model:<file>.glb` (the file in `shared/models/`), `kind` `object`, `sha256` of the file, `materials` to
  rename its materials to those of the catalogue. At most 20,000 triangles; it collides with its own mesh.
- **Ground**: `"terrain": {"height": [[first x, y, [before...], [after...]], ...], "layer": [...]}`. x and y are sample numbers of the
  whole map (`tile * 256 + sample`), heights the raw uint16 (one step is 5.3 cm), layers numbers of the plan. At most 65,536
  samples, all in one zone. Holes (255) belong to the pipeline's tunnels.
- **Note**: `"note": {"p": [...], "text": "..."}`: something to change in the pipeline. `status` lists them.
- **data** (start points, races, signs): kept and listed, not applied yet. They are in the base, not in the zones.
- `created` must be later than every edit there is: edits of one thing are a chain in that order. Changing a thing again may also
  rewrite its edit, as long as `before` stays and the edit is not in a published map.

## Conflicts

An edit is done only if the map is still as `before` says (within 5 cm, 0.3 degrees, one height step). Otherwise it is left out whole,
with what builds on it, and shown with the three states: before, after, map. Nothing is chosen. The rest goes on.

| `status` says | Meaning |
|---|---|
| to bring into BeamNG | the map is as before the edit |
| in the map already | the level's `shared_edits.json` has it |
| taken over by the pipeline | the map is as after the edit, but not through this command: `archive` it |
| in conflict | neither |

A level that holds an edit which was withdrawn or changed afterwards is refused: start from the published zone.

## What is synchronised

| Both ways | From BeamNG to Godot only | Not at all |
|---|---|---|
| lamps, benches, bins, rails, single trees, new houses, lights | roads, markings, walls, tunnels, bridges | car physics and models |
| ground height and layer | generated houses, until the index exists | shaders, light, picture quality |
| start points, races, signs as edits (format only so far); the time trials themselves go to Godot with `python -m shared.races` | far view and collision cells (worked out again) | menus, controls, Lua, GDScript |

Roads are changed in the pipeline, because the ground, walls, paint and traffic depend on them. In Godot one leaves a note there.

## Not done yet

- The far view (`farlod`, `farbld`, `fartrees`, in the base) is not made again after an edit.
- The index of the houses. Neighbouring tiles are not shown beside an opened one.
