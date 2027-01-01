# Data and cloud workflows

What the cloud container can and cannot reach, how data and test results get in and out (workflows, release assets, logs).

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## What the cloud container cannot reach

- The cloud container cannot reach data.geo.admin.ch, geodienste.ch or Overpass (proxy 403), and cannot download
  Actions artifacts; it can download release assets. `ponte_ref.yml` fetches a swisstopo/survey window on GitHub and
  commits it; `ponte_test.yml` builds the level to a DRAFT release (not public) whose zip the session can download.
  The raw window (rif/, 6 MB of swisstopo data) is not kept in git: run ponte_ref.yml on a scratch branch to get it
  again, and delete the draft release when the test is read.
- swisstopo (data.geo.admin.ch, api3), Overpass and the BFS register (public.madd.bfs.admin.ch) are blocked from the
  cloud container (proxy 403). Compute anything that needs them in a small GitHub workflow that commits its result
  to the branch (strade_extra.yml, paesi_interi.yml), and test the code locally with stand-in inputs first.
- The cloud container cannot reach data.geo.admin.ch and the other data hosts: run analyses that need the
  downloads on GitHub Actions (traffic_probe.yml), not locally.
- The cloud container cannot reach swisstopo: data packs come from a workflow that commits them to the branch
  (roofs_pack.yml, landmarks.yml). prepare_work.py crashed on the folder dati/far_imposters (fixed: folders skipped).
- The cloud container cannot reach swisstopo, Commons or Mapillary, and Actions artifacts and logs are blocked by
  the proxy: `.github/workflows/landmarks.yml` (bump its `# stamp:` line to rerun) commits a small dev pack to
  `beamng/verifica/monumenti/pack` and `landmarks_preview.py` renders before/after from it in about 4 min a site.
- Image sites are blocked from the cloud too (2026-12-15, reel "Magliasina a fuoco"): commons.wikimedia.org, Unsplash,
  Pexels, Pixabay, Flickr and Openverse answer proxy 403. Download stock photos on the PC (curl.exe) or ask michi.
- Overpass answered 502/504 from GitHub runners to every query on 2026-10-20, even 1 km boxes, for hours: read OSM
  from the Geofabrik extract with osmium instead (download_osm.py --add).
- The cloud container cannot upload release assets (uploads.github.com answered 415 through the gateway) and cannot
  dispatch a workflow that is not on the default branch (404): give a new workflow a push trigger on a stamp file of
  the branch (nightly_from_test.yml copies the draft test build to the nightly pre-release on GitHub's side).

## Data extracts and files

- Growing the area (area.py) changes what the pinned extracts in beamng/dati must cover: re-pinning them pulls newer
  data for the whole map. Add only what is new (download_gwr.py --add) and check the OSM extract's bbox.
  It also leaves the README/website map (web/map.svg) stale: v3.0.40 grew to 58.6 km2 and the map still showed
  56 km2 without Caslano until v3.1 (michi noticed). Rerun `python web/tools/make_map.py` (needs shapely, pyproj).
- `osm_area.json.gz` is Overpass `out geom`: a way's points are in its own `geometry`, the `node` elements are only
  tagged nodes, and the `bbox` is the nodes' bbox. Looking ways up through node elements found none near a Caslano
  slipway and the integrator wrongly reported Caslano missing from the extract (2026-10-20).
- A big grid is stored by Grid.save as `<name>.npy` + `.json` and the `.npz` is removed: checking
  `os.path.exists("dsm05.npz")` found nothing and the first test build fit no LiDAR plane (line heights only).
  Check both names, load with Grid.load("<name>.npz"), and grep the build log for what the step really used.

- `unzip -d a/b` makes `b` only: without `mkdir -p a` it stops with "cannot create extraction directory". The trial build of
  main lost its first run to this, and 25 minutes because nobody looked at it: look at a new workflow after its first minutes.

- PR #226 brought `props.py` of `ticino` to `main` without `dati/vanilla_shape_materials.json`, which only `ticino` had: the tests passed, the
  full build stopped after an hour. When code moves between the branches its data files move too: `tests/test_data_files.py` checks it.

- The same port left out the lines of `lamps.py` with which a level without `props/street_lights` gets that group: the step computed the lamps
  and wrote none, and `photo_details`, 54 steps later, stopped. After a port compare the lines added on one branch with the file on the other.
- A long build that stops at the first fault shows one fault a night. Beside the real build run one that writes down a step that fails and goes
  on with the next: it lists them all in one run (the trial of 2027-01-01, commit 5248b05c: `build_in_parts.py scout`).

## Getting results in and out

- Actions artifacts and run log zips are blocked by the proxy; `get_job_logs` with return_content works, and a
  long log is saved to a file to grep. The nightly also attaches its reports to the pre-release (nightly_reports.zip).
- The released zip downloads in seconds with curl from `github.com/.../releases/download/<tag>/<zip>`; extract it
  (5.5 GB) and run the step on the folder (`bng.LevelFiles`). jsdelivr is blocked: render3d's three.module.js comes
  from the npm tarball (`registry.npmjs.org/three/-/three-0.170.0.tgz`) into `WORK`.
- SendUserFile takes files under 20 MB.
- A workflow's commit step pushed nothing: `git pull --rebase` refused because street_collect also rewrote a file
  that was not committed (street_facades.json). Restore the rest (`git checkout -- beamng/dati`) before pulling.
  Tile results stay in the run's artifacts: rerun only the collect with mode=area from_run=<run id>.
- Actions caches are per branch: the first run of a new branch downloads everything again (about 13 min).
- A workflow edited by a script got a mis-indented step and failed at once on GitHub (no jobs): check every
  edited workflow with `python3 -c "import yaml; yaml.safe_load(open(f))"` before pushing.

- All workflows of the repository share 20 runners. While the Ticino builds its zones (18 at a time, hours) a nightly waits in the
  queue before it starts: look at the running jobs before promising a time.

## Checking a finish step on a released level

- Rerunning a finish step on the released folder for a preview: copy it with `cp -al` (bng.LevelWriter replaces
  files with os.replace, so the hard-linked original stays as it was). steep_skin on the whole map takes 10-12 min.
- A released zip can be checked in the cloud without a build: unzip the parts a finish step reads and run it on that
  folder (bng.LevelFiles takes a folder). pip install shapely pyproj rasterio opencv-python-headless playwright;
  render3d needs three.js from `npm pack three@0.170.0` (set render3d.THREE). Cameras placed by guess ended
  inside meshes: put them on a road vertex beside the target, at eye height, looking at it. The merged shapes
  (walls_m3_*) have their position at a corner of a 384 m chunk: a scratch script that read the shapes within
  200 m of a point missed the walls there.
- swissNAMES3D is not reachable, so `places.villages()` is empty: the spawn spheres of the released level
  (village names on their main road) stood in for testing direction_signs.
- A copy of a level for tests needs `gameplay`, `lua` and `scripts` beside `levels`: with `levels` alone level_check finds missing
  missions and a missing stream.lua that are not missing (2026-12-24).
- Pictures rendered while a step was still running on the same folder showed the old state, or half of the new one. Wait for the step's
  last line, or render another copy.
- `road_humps` alone takes many minutes: keep a copy of the level after each long step, and start the next trial from there.
