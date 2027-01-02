# Exporter: the BeamNG level as a package for the Godot game

Reads the released zips, unpacked (nothing is built again), and writes the folder `godot/FORMAT.md` describes. Python with numpy and Pillow (scipy for the check).

```
python shared/assets/fetch.py --release cc0
python shared/assets/make.py free --cc0 cc0
python godot/export/export_zone.py --src zone --src base --assets free --name magliaso --tiles 21:23,9:11 --out pkg/magliaso
python godot/export/check_package.py pkg/magliaso --src zone --src base
python shared/assets/check.py pkg/magliaso
python -m pytest godot/export/tests
```

A whole zone (`fetch_zone.py` downloads what it needs; `--zone far` is the coarse far view of the canton):

```
python godot/export/fetch_zone.py base base --far-of ti_1_0
python godot/export/fetch_zone.py ti_1_0 zone --base base
python godot/export/export_zone.py --src base --src zone --assets free --zone ti_1_0 --out pkg/ti_1_0
```

On GitHub `.github/workflows/godot_zones.yml` does this, and the `.pck`, for the zones in `zones.txt`; the files go to the draft release `godot-ticino`. At the end `zone_list.py`
writes `zones.json` (tiles and size of every zone) and checks the joints between all the zones on the release.
The job `game` puts the Windows game there as `TicinoDrive.zip` with `LEGGIMI.txt`; the line `game` alone in `zones.txt` makes only that; `rest` makes the zones that
are not on the release yet. Old packs do not open in the game of another
`BUILDER` (`build_pack.gd`): the run stops then, unless the line `new builder` allows it to remove everything on the draft first.
The line `to: godot-ticino-<name>` writes to another draft.
A line `ti_m1_0 @ ticino-zones-v40` takes that one zone from the finished zone zip of another draft instead of the slices (`draft_zone.py`): it cuts the slice itself
and lets the zone's own materials and pictures go before those of the base. Far view, water and spawn points stay those of `from:`. Name its neighbours in the
same run too (without `@`): they take the ground of their border from it, or a step is left at the joint.
The line `from: <release>` in `zones.txt` takes another source than `ticino-nightly`: `from: ticino-completo` is the draft `ticino_all.yml` writes to.

The zones are the same ones BeamNG plays. New houses come in with the step `house_looks` of `swap_buildings.yml` (`beamng/swap/all_lines.txt`), the ground repairs
(`low_tubes`, `clean_ground`) with the slices of `ticino_all.yml`; after those two workflows the export runs again.

- `--src` may be given several times: the base (`ticino_base_1.zip`) and one or more zones. A file is taken from the first that has it, so a
  package may cross the border of two zones (Magliaso needs `ti_0_0` and `ti_0_m1`).
- Run it again into the same folder: only what changed is made and written. Without `--name` and `--tiles` it takes those of the package that is there.
- `--tiles` is all of the package's tiles; one left out is removed.

| File | What |
|---|---|
| `axes.py` | the one place where BeamNG's axes and quaternions become Godot's |
| `shapes.py` | `.cdae` to levels and surfaces; `tdm.py` writes and reads the mesh file |
| `materials.py` | materials and the licence gate: what `shared/asset_map.json` does not clear goes out as a flat colour or not at all |
| `../../shared/` | the names (`ids`) and the hashes of the sources (`manifest`), one level made of links when there are several `--src` |
| `testcube.py` | the asymmetric box with letters: axes, winding, texture v, rotations |
| `check_package.py` | terrain, seams, counts, names, and the drawing against the collision cells |
| `join_far.py` | the last one, after `marks.py`, `shopwins.py`, `railings.py`: far levels in one mesh a tile, one value a house (format 2) |
| `preview/` | a bare Godot viewer for pictures of a package (not the game) |

- `free` holds the free textures and meshes `shared/asset_map.json` names. They take the place of the game's under the same ID; the meshes are
  called `free.<name>`. Verge grass (`shared.ids.is_cover`) goes out as instances of the group `cover`, without `ids`.
- `origins.json` says for each picture and mesh which file of the level or of the free assets it comes from; `shared/assets/check.py` reads it.

What does not go out is counted in the manifest's `skipped`; the textures held back are in `withheld`.
