# Fast tests of the pipeline

`beamng/pipeline/tests` holds a pytest suite for the pure and geometric functions of the pipeline that past
sessions broke or found fragile (see `CLAUDE.md`). Every test builds its own small input (a few points, a shapely
polygon, a two-quad DAE in a temporary folder): no downloads, no `WORK` data, no level, no swisstopo. The whole
suite runs in about a second.

## Running them locally

From the repository root, with the pipeline's libraries installed (the pinned versions in
`beamng/pipeline/requirements.txt`, the same the workflows install) plus pytest and ruff:

```bash
pip install -r beamng/pipeline/requirements-dev.txt   # requirements.txt + pytest, ruff

python -m pytest beamng/pipeline/tests            # all tests
python -m pytest beamng/pipeline/tests -k walls   # only the tests whose name has "walls"
python beamng/pipeline/tests/ruff_check.py        # the lint (below)
```

No `MAGLIASO_*` variable is needed: `tests/conftest.py` points `MAGLIASO_ROOT`, `MAGLIASO_DATASET`,
`MAGLIASO_BEAMNG_USER` and `MAGLIASO_BEAMNG_GAME` into a temporary folder before any pipeline module is imported
(`config.py` creates `DATA` and `WORK` at import and stops with a ConfigError without `MAGLIASO_ROOT`), and sets
`MAGLIASO_ENV_FILE` to the null device so your own `beamng/pipeline/.env` is not read. Your own build environment
is not touched. `tests/test_config_paths.py` checks the path rules of `config.py` in separate Python processes.

## What is covered

| File | Module | What it checks |
|---|---|---|
| `test_config.py` | config | LV95 <-> world and WGS84 round trips, x = east / y = north, true scale `K`, the terrain block covers the area |
| `test_config_paths.py` | config | paths from environment / `.env` / defaults, ConfigError on a missing ROOT, a relative or foreign path, a missing parent or dataset, a bad `.env` line |
| `test_bng_dae.py` | bng, optimize_level, patch_release | `MeshBuilder.write_dae` read back: positions relative to the origin, node name `_a<detail>`, welded corners, uvs moved by whole tiles, colours, trimmed numbers, detail levels; `read_dae` / `rewrite_dae` |
| `test_walls.py` | walls | `wall_side` (high and low side, read beyond the DTM smear), `ring_smooth` (teeth go, long steps stay, around the closed ring), `_no_slivers`, `_plane_z`, `_xy_width`, `grid_sample` |
| `test_road_seams.py` | road_seams | `_set_z` (only `g-pa`, no trailing zeros), `seams` + `lifts`: only the low piece is ramped, never the high one, no seam for joints or two levels |
| `test_ai_roads.py` | ai_roads, islands | `weld` (T junction, end to end, snap to a node, no weld onto an overpass or a road heading away, the other road's ends never move), `clean_nodes`, `smooth_widths`, `lanes`; `islands._ease` never moves a pinned end |
| `test_races.py` | races | start orientation on north-south roads (where the v3.0.40 convention was wrong), the race path (start 15 m before the line, checkpoints, ids), `trim_ends`, `route_line` chaining the named pieces (`_g`, `_i`, not `_j`) and preferring the cantonal road |
| `test_stazioni_sotto.py` | stazioni_sotto, stazioni_ticino | on a small level (.dae and .cdae): no terrain, yard or low wall left over a station's floors, the steps closed, the flight of a footbridge, the wall beside and the railway untouched, a second run a no-op; every canopy column stands on a floor |
| `test_stazioni_ticino.py` | stazioni_ticino, zone_steps | each of the five stations builds in its zone and never in the Malcantone, the boxes of `PLACES` are the outlines, every photo has author and licence |
| `test_zone_steps.py` | zone_steps, build_level | which finish steps run in the Malcantone and in the Ticino zones, that each hand-made place is built by some zone, a step with nothing to do, a stopped `perf_*` step put back, `--rest`, `--minutes` |
| `test_zone_names.py` | zone_names | pictures and materials named by their content, the shapes following, a second run changes nothing |
| `test_markings_rules.py` | markings_rules | interval helpers, `axis_of`, the rules dataset, `give_way_drivability` (a short piece of lower drivability, the road kept whole), `signals_json` |
| `test_traffic_lights.py` | traffic_lights | a small level (crossroads, T, signalled crossing): every head faces its approach, off the carriageway, near its line, its instance bound to its own AI edge; phases, ids used once, idempotent, old lights out; the swap on a finished zone; the signals kept in dati. `TRAFFIC_LIGHTS_LEVEL=<levels/name>` checks a real level, `BEAMNG_TRAFFIC_SIGNALS_LUA=<core/trafficSignals.lua>` runs the game's own Lua on it (`signals_game.lua`: the stand-ins) |
| `test_gomme_lua.py` | mod/lua `magliaso/gomme.lua` | only the beams of the rubber get no breaking strength, again after a reset; loaded into the vehicles on our maps only (needs lupa) |
| `test_straight_lines.py` | straight_lines | pieces of a road joined, the curve along an edge (lay-bys, narrow asphalt), runs of the old lines, even dashes, a wobbly line laid straight |
| `test_lines_orto.py` | lines_orto | old paint goes where the photo sees the road and stays elsewhere with square ends, old lines led to new ones, levels at a bridge, a line under a kerb moved in, crossings and words kept |
| `test_wheel_ramps.py` | wheel_ramps | a road slab, a pavement and a high wall on a small level: the edges get ramps that start at the border and end in the ground, the wall gets none, no vertical step of 2-20 cm is left, a second run writes the same; no ramp on a wall beside the road or on a rising one, no open side over rolling ground, `road=`, a level without roads |
| `test_edge_bites.py` | edge_bites, edge_lips | a notch filled to the straight line with the road's heights and picture (drawn and collision), a step in the outline becomes a bend, nothing in a wall, behind one, over a drop or in the green between two roads; the missing slopes reach the ground, none over a lower yard or at a cliff, and share their feet round a green; a second run adds nothing |
| `test_one_ground.py` | one_ground, road_humps, pavements, wall_tops, ground_colours | each v3.6 step on a small level made in the test (terrain, a road, a skin, a pavement as .cdae): the terrain takes the place of the skin, also across the joint of two tiles, and nothing outside it moves; an edge athwart the grid is no saw; the old teeth beside a road get lower and the step under a wall stays; paved edges become ground and a paved square stays; one wrong vertex goes back and a real bend stays; a climbing pavement becomes level, and its picture is laid on again; straight tops; texture sizes in squares |
| `test_bank_ground.py` | bank_ground | a mosaic of layers on a steep bank becomes one piece in the direction it falls (five directions), the bank of a meadow stays meadow, moss in a wood stays; the step in the ground under a wall is no bank; the pictures have the mean of the game's and go on over their edges; a second run changes nothing |
| `test_pasta_bus.py` | pasta_bus | the yellow bus and the police cars: every material, texture and plate they name is there, one plate text, the police group, no real brand, the step twice |
| `test_cronoscalata.py` | cronoscalata | which places the cut of a hill climb level keeps, the paths it rewrites, a level and a script folder of its own for each race |

## Expected failures (xfail)

A test that shows a bug in the pipeline is not "fixed" by changing the pipeline: it is marked
`@pytest.mark.xfail(strict=True, reason=...)` and listed here. `strict` means that once the bug is fixed the test
passes and pytest reports it as XPASS (a failure): then remove the mark.

- `test_bng_dae.py::test_patch_release_read_dae_with_lods`: `patch_release.read_dae` reads the vertices of the
  first geometry but the triangles of all of them, so a DAE with detail levels comes back wrong. Known and left on
  purpose (CLAUDE.md, road_seams).
- `test_walls.py::test_add_photo_pieces_runs`: `walls.add_photo_pieces` uses `PIECE`, which walls.py never
  defines (NameError). The function has no caller (photo wall textures are off), so no build reaches it.

## The lint

`tests/ruff_check.py` runs ruff with only F821 (undefined name), F811 (redefined name) and F401 (unused import), no
style rules. The pipeline had 126 such findings when the check was added (mostly imports repeated in a second
import line); they are the baseline `tests/ruff_baseline.json`, keyed by file, code and message without line
numbers. Only a finding that is not in the baseline fails. After cleaning some up, run
`python beamng/pipeline/tests/ruff_check.py --update` to shrink it. Two of the baseline findings are F821:
`walls.py` `PIECE` (the xfail above) and `traffic_report.py` `prev` (assigned at the end of the loop before it is
read on a later pass: not an error at run time, ruff cannot tell).

## In GitHub Actions

`.github/workflows/tests.yml` runs both on a push to main and on pull requests to main that touch
`beamng/pipeline/**` (or the markings rules dataset), with Python 3.11 and the versions of `nightly_build.yml`.

## Adding a test

Keep each test under a second and its input synthetic. When a session fixes a geometric bug, a test that builds
the smallest case of it (as `test_lift_ramps_the_low_piece_and_never_the_high` for the road seams) keeps it from
coming back.
