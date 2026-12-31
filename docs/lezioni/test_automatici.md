# Fast tests of the pipeline (beamng/pipeline/tests, 2026-12-21)

- `python -m pytest beamng/pipeline/tests` runs in about 1 s with synthetic inputs (docs/tests.md); tests.yml runs it
  and the lint on pushes/PRs to main. A test that shows a pipeline bug is marked xfail(strict) and listed in
  docs/tests.md, never "fixed" in the same change.
- The first ruff run (F821/F811/F401) found `walls.add_photo_pieces` using `PIECE`, defined nowhere (dead code, NameError
  if called) and over a hundred repeated or unused imports. They are the baseline tests/ruff_baseline.json; only new findings fail.
  Do not "clean" F401 imports blindly: another module may import the name through that module.
- Wrong assumptions while writing the tests: markings_rules signal directions are 2D (a 3D `d` breaks `r.T[i] @ d`);
  road_seams.lifts leaves ~1-2 mm at a seam's corner (samples every SAMPLE m, centred), not 0; ai_roads.smooth_widths
  ramps a widening by W_STEP per 4 m, so a short road never reaches the new width; clean_nodes drops the node where
  the line turns back, not the spike after it; the WGS84 <-> LV95 round trip through pyproj is ~1 mm, and grid north
  is ~1 degree off true north here (20 m over 1.1 km).
- A new workflow that only runs on main cannot be dispatched from the cloud before it is merged: to check it once,
  add the thread branch to its push branches, push, read the run, then take the branch out again.
- **`ruff_check.py` passed without ruff (2026-12-25)**: `python -m ruff` with no such module ends with code 1 and prints nothing on stdout, which was
  read as "no findings" ("0 in the baseline", the whole baseline listed as fixed). It stops with an error now: `pip install ruff` first.

- Run the suite in a shell without `MAGLIASO_*` variables and without `PYTHONPATH` (2026-12-29): with a zone set, 12 tests or more fail that have nothing wrong.
- Run one test folder per pytest call (2026-12-31). A list of files from several folders fails at collection (each has its own conftest), and
  `beamng/launcher/Online/test_*.py` are scripts that take a path from the command line: collected by pytest with my file list as arguments,
  `test_online_lua.py` was written over with 2 bytes. `git status` after a test run showed it. `beamng/ticino/tests` needs `pip install lupa`.
