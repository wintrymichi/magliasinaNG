# Malcantone (Strada Cantonale Magliaso → Pura and surroundings): the BeamNG map pipeline

This pipeline rebuilds the Malcantone (Ticino) at 1:1 scale as a BeamNG.drive level (`magliaso_pura`, version 0.39). The level covers about 52 km² between Ponte Tresa, Caslano, Magliaso, Agno, Bioggio, Manno, Gravesano, Arosio, Cademario, Novaggio, Astano and Sessa. At its centre is the Strada Cantonale from Magliaso to Pura of the 1.x versions; to the east is the cantonal road from Magliaso to Gravesano, along the lake to Agno and then along the foot of the mountains through Bioggio and Manno. The work combines two kinds of source:

- the **366 street panoramas** of the dataset along the cantonal road (`C:\Users\michi\Documents\magliasinaNG`: 363 from October 2022, 3 from 2013/2014), used for camera poses, objects, road markings, textures and validation;
- the **official data from swisstopo and the Ticino official survey**, used as the metric reference for the whole area: terrain, road network (swissTLM3D), carriageways, buildings, walls and trees.

For players, installation and troubleshooting are in the [main README](../README.md); what changed in each version is in [`CHANGELOG.md`](../CHANGELOG.md). This file is for whoever wants to build the level or change the pipeline.

## Contents of this folder

| Folder | What's in it |
|---|---|
| `pipeline/` | all the scripts, from data download to verification; `config.py` holds the paths |
| `verifica/` | `VERIFICA.md` (comparison with all 1464 views), the agreement chart along the route, per-view metrics (`metrics_final.json`, and `metrics_full1.json` before the last correction round) |
| `dati/` | lightweight computed results, to rebuild the level without redoing the long steps: calibrated panorama poses (`poses.json`), road axis, road markings and their 2022 state, guardrails, retaining walls and wall heights, fences, street lamps, poles and signs, street furniture, trees and shrubs; for v2.0 the bridges with the manual corrections (`ponti.json`) and the Magliaso–Gravesano cantonal road (`cantonale_gravesano.json`); for v2.2 the roads of the new corridors (`strade_extra_v22.json`) |

The **ready-made mod** is in the [v2.8 release](https://github.com/wintrymichi/magliasinaNG/releases/tag/v2.8): the level built from scratch with every finishing step by the *final build test* workflow (`.github/workflows/final_build_test.yml`), tested in the game and published unchanged by `.github/workflows/release_v2.8_tested.yml`. The [v2.7 release](https://github.com/wintrymichi/magliasinaNG/releases/tag/v2.7) was the v2.6 zip passed through the four v2.7 patch scripts by `.github/workflows/release_v2.7.yml`. The [v2.6 release](https://github.com/wintrymichi/magliasinaNG/releases/tag/v2.6) is the [v2.4](https://github.com/wintrymichi/magliasinaNG/releases/tag/v2.4) zip passed through `optimize_level.py` (v2.5: same geometry, lighter for the game) and the grass step (v2.6: the new grass). Since v2.8 those steps run inside the build (see [Start here](#start-here)). The v2.4 zip is what the `.github/workflows/release_v2.4.yml` workflow builds from scratch on a GitHub server: it downloads the data, builds the level, checks it with `check_level.py` and `drive_test.py` and publishes it. It is built with `MAGLIASO_NO_PHOTO_TEXTURES=1`, so it contains no street photos: façades, roofs and walls have original textures drawn by the pipeline in the measured colours, and sign plates are plain-coloured. The cantonal road's objects derived from the photos (road markings, street lamps, poles, signs, street furniture) are taken from the v1.1 release and placed on the new surfaces (`carryover.py`).

Every version is on the [releases](https://github.com/wintrymichi/magliasinaNG/releases) page:
- **v1.0**: only the cantonal road corridor.
- **v1.1**: the cantonal road with smooth roads and a clear carriageway (`patch_release.py`, `.github/workflows/release_v1.1.yml`).
- **v2.0**: the 51 km² area with the whole road network, the bridges and the cantonal road to Gravesano (`release_v2.0.yml`).
- **v2.1**: road markings on the whole network, trees out of the clearance envelope, AI traffic, railway (`release_v2.1.yml`).
- **v2.2**: street photo review, façades, guardrails on the whole network, new roads towards Arosio and Caslano (`release_v2.2.yml`).
- **v2.3**: fixes after the first in-game tests, lighter woods (`release_v2.3.yml`).
- **v2.4**: houses from every side, OSM surfaces, grass, palms, vineyards, rivers (`release_v2.4.yml`).
- **v2.5**: the v2.4 zip made lighter for the game (`optimize_level.py`).
- **v2.6**: the game's own grass and flowers (`groundcover.grass_step`).
- **v2.7**: the road markings of the network redrawn as Swiss markings (`markings_clean.py`, `markings_net.markings_step`); dirt and gravel roads and paths flush with the ground (`network_mesh.unpaved_step`); every measured tree back on the slopes away from the roads, drawn as imposters (`far_trees.py`, `far_trees.far_trees_step`); the Swiss road signs of the whole network (`signs_net.signs_step`).

The metrics in `verifica/VERIFICA.md` concern the cantonal road in the local version with photographic textures and the v1.0 geometry. The verification of the latest version is in `verifica/check_level.json` (automatic checks over the whole map), `verifica/drive_test.json` (virtual drive test) and `verifica/REVISIONE.md` (street photo review); the bridge profiles are in `verifica/ponti/`.

## Start here

**What the pipeline does.** It reads open data for the area and writes a complete BeamNG.drive level folder (`levels/magliaso_pura`), then zips it as a mod. Every step is a separate Python script that reads the previous steps' results from a working folder and writes its own; the order is in [Script order](#script-order-pipeline-folder). The small results that are expensive to recompute or need the local panoramas (poses, markings, colours, guardrails, OSM and GWR extracts) are pinned in `dati/`, so a build on another machine needs neither the game nor the panoramas.

**Ways to get a level:**

| You want to… | Do this | Time |
|---|---|---|
| build the level from scratch and test it in the game | GitHub *Actions* → *final build test* → *Run workflow* ([`final_build_test.yml`](https://github.com/wintrymichi/magliasinaNG/blob/e9ac2c0/.github/workflows/final_build_test.yml)): the zip and the checks as an artifact | about 1 h 45 |
| publish the zip tested in the game | GitHub *Actions* → *Release v2.8 (tested zip)* → *Run workflow* with the run id and the md5 of the tested zip ([`release_v2.8_tested.yml`](https://github.com/wintrymichi/magliasinaNG/blob/e9ac2c0/.github/workflows/release_v2.8_tested.yml)) | minutes |
| publish a release built from scratch in one go | GitHub *Actions* → *Release v2.8* → *Run workflow* ([`release_v2.8.yml`](https://github.com/wintrymichi/magliasinaNG/blob/e9ac2c0/.github/workflows/release_v2.8.yml)) | a few hours |
| build it on your own machine | the commands under [Building without the game](#building-without-the-game) | depends on the machine, plus the downloads |
| run some finishing steps again on the built level | `python build_level.py --finish <step> [<step> ...]` (the steps of `build_level.FINISH`) | minutes |

Since v2.8 everything that came after v2.4 as a patch script on the previous zip (v2.5 to v2.8) is part of the build:
`build_level.py` builds the level and then runs its finishing steps on the level folder, in this order
(`build_level.FINISH`; the ground first, then what stands on it):

| Step | Function | Since |
|---|---|---|
| `optimize` | `optimize_level.level_step`: merged tiles, welded meshes, culling | v2.5 |
| `grass` | `groundcover.grass_step`: the game's grass and flowers | v2.6 |
| `unpaved` | `network_mesh.unpaved_step`: dirt and gravel roads and paths flush with the ground | v2.7 |
| `markings` | `markings_net.markings_step`: the road paint redrawn as Swiss markings | v2.7 |
| `far_trees` | `far_trees.far_trees_step`: every measured tree back on the slopes, as imposters | v2.7 |
| `signs` | `signs_net.signs_step`: the Swiss road signs of the network | v2.7 |
| `paved_edges` | `network_mesh.paved_edges_step`: the ground raised to the edges of the paved surfaces | v2.8 |
| `wall_fill` | `walls.wall_fill_step`: the ground behind the walls shaded like the terrain, no grass through it | v2.8 |
| `understory` | `understory.understory_step`: darker forest floor, undergrowth | v2.8 |
| `lamps` | `lamps.lamps_step`: street lamps in the villages, every lamp lit at night | v2.8 |
| `roadside` | `poles.roadside_step`: delineators and wooden pole lines | v2.8 |
| `catenary` | `railway.catenary_step`: the overhead line of the railway | v2.8 |
| `signs_more` | `signs_more.signs_more_step`: warning and parking signs nobody mapped | v2.8 |
| `lake` | `water.lake_step`: piers and boats | v2.8 |
| `house_details` | `buildings_mesh.house_details_step`: gutters, downpipes, aerials, dishes, solar panels | v2.8 |

Each step reads and writes the level folder (`bng.LevelFiles`): files whose bytes do not change keep their date, so
the game converts again only the shapes a step changed. The reports of the steps go to `work/reports/<step>.json`.
`build_level.py` sets `MAGLIASO_OSM_PINNED=1` for them when it is not set (OpenStreetMap from the extract in `dati/`).
`package.py` zips the level and prints the digest of the zip (entries, sizes and CRCs, the random persistent ids left
out): the build test and the release of the same commit give the same digest.

```bash
python build_level.py                        # the level and its finishing steps
python build_level.py --finish lamps         # one finishing step again
python package.py magliaso_pura_v2.8
```

### Requirements

Python 3.11 or newer with the packages the workflow installs:

```bash
pip install numpy scipy shapely rasterio pyproj scikit-image opencv-python-headless pillow requests matplotlib pyogrio
```

The exact versions are pinned in [`release_v2.4.yml`](https://github.com/wintrymichi/magliasinaNG/blob/e9ac2c0/.github/workflows/release_v2.4.yml). The street photo steps (`segment_views.py`, `sv_segment.py`) also need PyTorch with CUDA; the release build does not run them.

### Paths and environment variables

`pipeline/config.py` holds every path. The defaults are the author's Windows machine; on any other machine set them with environment variables:

| Variable | What it points to | Default |
|---|---|---|
| `MAGLIASO_ROOT` | heavy data: `data/` downloads, `work/` intermediate results, `dist/` mod zips | `D:\beamng_magliaso` |
| `MAGLIASO_DATASET` | the repository root (panorama metadata and, locally, the images) | `C:\Users\michi\Documents\magliasinaNG` |
| `MAGLIASO_BEAMNG_USER` | the game's user folder; the level is written to `levels/magliaso_pura` inside it | `%LOCALAPPDATA%\BeamNG\BeamNG.drive\current` |
| `MAGLIASO_BEAMNG_GAME` | the game's install folder (vanilla assets); `/nonexistent` to build without the game | Steam's `BeamNG.drive` folder |
| `MAGLIASO_LEVEL_DIR` | where the level folder is written | `<BEAMNG_USER>/levels/magliaso_pura` |
| `MAGLIASO_REFERENCE_ZIP` | the v1.1 release zip, source of the cantonal road's objects (`carryover.py`) | `<ROOT>/dist/magliaso_pura_v1.1.zip` |
| `MAGLIASO_NO_PHOTO_TEXTURES` | `1` (default): no street-photo imagery in the level. `0` only for private study, never distributed | `1` |

## Building the level

### Locally, with the game and the panoramas

On Windows, with the default paths of `config.py`:

```bash
D:/beamng_magliaso/venv/Scripts/python.exe -u build_level.py
```

### Building without the game

Without the game and without the panoramas, the same steps as [`release_v2.4.yml`](https://github.com/wintrymichi/magliasinaNG/blob/e9ac2c0/.github/workflows/release_v2.4.yml). The workflow first downloads the v1.1 release zip into `$MAGLIASO_ROOT/dist` (`gh release download v1.1`): the build takes the cantonal road's objects from it.

```bash
export MAGLIASO_ROOT=/path/data MAGLIASO_DATASET=$PWD MAGLIASO_BEAMNG_USER=/path/beamng_user
export MAGLIASO_BEAMNG_GAME=/nonexistent MAGLIASO_NO_PHOTO_TEXTURES=1 MAGLIASO_REFERENCE_ZIP=/path/magliaso_pura_v1.1.zip
cd beamng/pipeline
python prepare_work.py && python download_swisstopo.py && python download_av.py && python download_tlm.py && python download_gwr.py
python build_rasters.py && python landcover.py && python extract_buildings.py && python missing_buildings.py && python trees.py
python network.py && python network_surface.py && python build_level.py
python check_level.py && python drive_test.py
python package.py magliaso_pura_v2.4
```

### After the build

Since v2.5 the mod zip comes from `optimize_level.py` (merged tiles, detail by distance, lighter road strips):

```bash
python optimize_level.py "$MAGLIASO_BEAMNG_USER/levels/magliaso_pura" "$MAGLIASO_ROOT/dist/magliaso_pura_v2.5.zip"
```

`build_level.py --reuse-roads` redoes all the stages except the road network, which is the longest (about 13 minutes). It reuses the road meshes of the previous build and `work/roads_state.npz`.

Since v2.2 the level never contains images taken from the street photos: this is the default behaviour
(`config.NO_PHOTO`). Only `MAGLIASO_NO_PHOTO_TEXTURES=0` brings back the photographic textures of the local 1.x
versions, for private study; that version must not be distributed.

The road surface (`roadheight.py` → `work\road_surface.npz`) is computed at the first stage that uses it; delete it to recompute it, for example after changing the parameters in `surface_fit.py`. Guardrails and walls near the road are realigned to the new surface during the build. `guardrails2.py` and `wall_caps.py` read the surface only when those steps are redone.

### Older steps

To update the v1.0 zip without the working data (about 5 minutes; requires numpy, scipy, shapely and rasterio):

```bash
python patch_release.py magliaso_pura_v1.0.zip magliaso_pura_v1.1.zip
```

The photo verification of the cantonal road (local only, with the game) takes three steps:

1. `validation.py make <indices> 90`, or `makefull` for all 366 panoramas;
2. `run_validation.ps1`: for the full tour the JPEG screenshots must be moved to `work\validation_full\game`;
3. `validate_metrics.py <tag>`, or `validate_metrics.py <tag> full` followed by `verify_report.py <tag>`.

## Coordinate system

The reference system is LV95 (EPSG:2056) with local origin E 2 710 830 / N 1 094 360, transformed as follows:

```text
x = (E − E0) / K
y = (N − N0) / K
K = 1.000137497   (LV95 scale factor at the origin)
```

Heights are orthometric (LN02). The BeamNG terrain measures 12.3 × 12.3 km: 8192 × 8192 samples at 1.5 m, with the south-west corner at x = −7230, y = −4731 (v1.x: 4096 × 4096 m at 1 m). The whole level (terrain, roads, buildings, objects, cameras) uses this same system.

## Script order (`pipeline` folder)

| Stage | Script | Result |
|---|---|---|
| Data | `download_swisstopo.py`, `download_av.py`, `download_tlm.py` | swissALTI3D 0.5 m and 2 m, swissSURFACE3D 0.5 m, SWISSIMAGE 2 m (10 cm and LiDAR along the cantonal road with `--route-extras`), swissBUILDINGS3D, swissNAMES3D, Copernicus GLO-30; Ticino official survey (WFS geodienste.ch); swissTLM3D (roads, railways, watercourses) read piecewise from the national package |
| Rasters | `build_rasters.py`, `landcover.py`, `extract_buildings.py`, `lidar_extract.py` | DTM/DSM 0.5 m, orthophoto, land cover, buildings, LiDAR points near the road |
| Camera poses | `calibrate_attitude.py`, `refine_poses.py`, `solve_poses.py`, `calib_camheight.py` | position and orientation of every panorama, registered on the orthophoto to about 0.3 m (Viterbi along the trajectory) |
| Segmentation | `segment_views.py` | Mask2Former Swin-L (Mapillary Vistas) on all views |
| Road | `road_profile.py`, `road_strip.py`, `pano_strip.py`, `roadheight.py`, `surface_fit.py` | road axis and cross-section; "rectified strips" from the orthophoto and the panoramas; idealised surface of the paved areas: smooth, robust fit to the DTM (thin plate, Tukey weights), flat cross-section and stiffer profile on the cantonal road's carriageway, bridges rebuilt over the gaps in the DTM, steps where two surfaces lie at different heights |
| Road markings | `markings.py`, `markings_photo.py`, `markings_raster.py`, `marking_votes.py`, `markings_state.py` | lines from the orthophoto verified in the photos; state of October 2022: stretches without markings, red bands, shifted centre line |
| Walls and barriers | `roadside_walls.py`, `wall_caps.py`, `guardrails.py`, `guardrails2.py`, `fences.py` | retaining walls; visible wall height measured in the photos (removing false LiDAR ridges: roofs, balconies, guardrails above the walls); guardrails; railings and fences on the walls |
| Objects | `poles.py`, `lamps.py`, `objects.py` | poles, signs (with the image of the plate), triangulated street lamps, street furniture |
| Vegetation | `trees.py`, `understory.py`, `clearance.py` | trees from the normalised surface model (position, height, crown), hedges and bushes; no trunks on paved surfaces, shrubs and hedges set back from the edge |
| Textures | `terrain_colors.py`, `texture_buildings.py`, `texture_walls.py` | colours measured in the photos; façades and walls projected from the panoramas |
| Level | `build_level.py` | all stages, from the road to the spawns, plus `info.json` |
| Verification | `validation.py`, `run_validation.ps1`, `validate_metrics.py`, `verify_report.py`, `bng_lua/magliaso_validate.lua` | in-game camera tour at the photo poses (all 1464 views too), comparison by segmentation, check of the road network for the AI, `VERIFICA.md` report |
| Correction | `photo_votes.py`, `missing_veg.py` | multi-view label votes; shrubs that the photos show and the game doesn't (from the comparison over the whole dataset) |
| Network (v2.0) | `network.py`, `network_surface.py`, `network_mesh.py`, `bridges.py`, `water.py`, `places.py`, `strade_extra.py` | swissTLM3D road and trail network, smooth profile, drivable surfaces, bridges, lake, villages, Magliaso–Gravesano cantonal road |
| Verification (v2.0) | `check_level.py`, `review_map.py`, `bridge_report.py`, `render3d.py` | checks over the whole map, 3D screenshots, bridge sheets |
| Without the game | `prepare_work.py`, `vanilla.py`, `carryover.py`, `ogr_tin.py` | cloud build: lightweight results from `dati/`, vanilla files and the cantonal road's objects from the v1.1 zip, reading of the swissBUILDINGS3D TINs |
| Street photos (v2.2) | `sv_segment.py`, `sv_facades.py`, `sv_guardrails.py`, `sv_walls.py` | coverage (metadata), review panoramas stored locally, segmentation of the roadside band; measurements: façade colour, shutters, guardrails, wall material |
| Buildings (v2.2) | `download_gwr.py`, `missing_buildings.py`, `bld_textures.py`, `facades.py` | building register, missing and demolished buildings, original textures, per-house façades |
| Review (v2.2) | `sv_review.py`, `qa_log.py`, `review_report.py`, `drive_test.py`, `drive_context.py`, `screenshots.py` | photo/map comparison from the same camera, log of the reviewed places, `verifica/REVISIONE.md`, virtual drive test, screenshots |
| Graphics (v2.4) | `osm_surface.py`, `surface_textures.py`, `groundcover.py`, `palms.py`, `vineyards.py`, `rivers.py` | road and trail surfaces from OSM with their textures, grass and flowers, palms, vineyard rows, water in the rivers |
| Package | `package.py` | mod zip in `<MAGLIASO_ROOT>/dist` |
| Grass (v2.6) | `groundcover.py`, `groundcover.grass_step` | grass and flowers with the game's textures; a finishing step of the build |
| Road signs (v2.7) | `signs_ch.py`, `signs_net.py`, `signs_net.signs_step` | the Swiss signals drawn as textures; where they stand from OpenStreetMap (mapped signs and the rules); a finishing step of the build |
| Road markings, cleaned (v2.7) | `markings_clean.py`, `markings_net.markings_step` | the paint traced by `network_markings.py` redrawn as Swiss markings (smooth lines, regular dashes, standard crossings, no blobs); a finishing step of the build |
| Unpaved surfaces flush (v2.7) | `network_mesh.unpaved_step` | the terrain raised to the edges of the dirt and gravel meshes (no trench beside them, never over a road face) and their outer edges lowered onto it: 1-2 cm between track and ground instead of about 0.3 m; into a built zip, before `markings_net.markings_step` (the paint follows the faces) |
| Far trees (v2.7) | `far_trees.py`, `far_trees.far_trees_step` | the trees the thinning leaves out, as three drawn models in three shades with an imposter detail level; a finishing step of the build |
| Ground behind the walls (v2.8) | `walls.carve_terrain`, `walls.wall_fill_step` | the terrain keeps the ground behind the retaining walls, no backfill mesh; no game grass over walls lower than the grass |
| Street lamps (v2.8) | `lamps.lamps_step`, `lamps_tour.py`, `run_lamps_screenshots.ps1` | a street lamp of the game's Italy model every 30 m along the roads of the villages (where the Federal Register has at least 6 buildings within 45 m), beside the carriageway; the lights of the street lamps; into a built zip; the places and views of its check, rendered with `render3d.py` or in the game (with the frame rate and the peak memory) |
| Undergrowth (v2.8, v3.1) | `understory.understory_step`, `groundcover.py` (`understory_objects`), `understory_tour.py`, `run_understory_screenshots.ps1` | the forest floor layers a darker olive; v3.1: a wild wood around the camera (three GroundCovers of the game's models: ferns, shrubs and brambles, dead wood and stones), sparse in the shade, thick in the light of the wood's edge and the canopy gaps (light twins of the forest layers); verge twins of the forest layers along roads, paths, walls, buildings and the railway, without them; a finishing step of the build |
| Delineators and pole lines (v2.8) | `poles.roadside_step`, `roadside_tour.py`, `run_roadside_screenshots.ps1` | delineator posts (pipeline meshes, no collision) along the 6 m roads outside the villages; lines of the game's wooden pole with a cable along the country roads past houses; a finishing step of the build |
| Paved edges flush (v2.8) | `network_mesh.paved_edges_step` (with `network_mesh.unpaved_step`), `paved_tour.py`, `run_paved_screenshots.ps1` | the terrain raised to 4 cm under the outer edges of the asphalt, sett, cobble and pavement meshes (the meshes unchanged), not within 2 m of a guard rail, fence, wall, building, the railway or a bridge parapet; into a built zip, before the other v2.8 patches (it changes the terrain heights) |
| Warning and parking signs (v2.8) | `signs_more.py`, `signs_more.signs_more_step`, `signs_ch.py` (1.03, 1.04, 1.13, 1.15, 1.16, 1.23, 1.24), `signs_more_tour.py`, `run_signs_more_screenshots.ps1` | the signs OpenStreetMap does not map, by the Swiss rules: curve warnings before the unexpected sharp curves of the main roads outside the villages, the warnings of the level crossings, the hazards OSM records on a road, the parking signs at the public car parks; put up as `signs_net.signs_step` does, into a built zip (after `network_mesh.paved_edges_step`: the poles stand on the ground) |
| Piers and boats (v2.8) | `water.lake_step`, `lake_tour.py`, `run_lake_screenshots.ps1` | the piers OpenStreetMap maps on the Swiss shore (fixed on wooden posts or floating on pontoons, a plank deck drawn here) and low-poly boats at the piers where boats moor; meshes in 512 m tiles in `props/lake`; a finishing step of the build |
| House details (v2.8) | `buildings_mesh.house_details_step`, `houses_tour.py`, `run_houses_screenshots.ps1` | gutters along the eaves of every pitched roof and downpipes at the ends of their runs, from the roof meshes of the level; on the houses of the Federal Register, by a rule, TV aerials, satellite dishes and solar panels; meshes in 512 m tiles (panels 1024 m) in `buildings/details`, no collision; a finishing step of the build |
| Railway overhead line (v2.8) | `railway.catenary_step`, `catenary_tour.py`, `run_catenary_screenshots.ps1` | the axes of the tracks from the sleepers of the railway meshes; masts, cantilevers, messenger and contact wires of the FLP and the SBB line; a finishing step of the build |
| The v2.8 zip | `build_level.py` (`FINISH`), `package.py`, `v28_tour.py`, `run_v28_screenshots.ps1` | the level built from scratch with its finishing steps in their order (the ground first, then what stands on it), as `release_v2.8.yml` and the *v2.8 build test* workflow (`v28_build_test.yml`) run them; the 42 views of the nine checks together, for the test of the whole zip in the game (`verifica/v2.8/final_test_plan.md`) |
| Optimisation (v2.5) | `optimize_level.py`, `mesh_strips.py` | built level (folder or zip) → lighter mod zip: merged tiles, shared vertices, simpler road strips, detail by distance |
| Patching a release | `patch_release.py` | applies the v1.1 fixes (roads, terrain, road markings, AI, objects, vegetation) to an already built zip, using only the zip and `dati/` |

## Working data

The heavy data (not in the repository) is in `D:\beamng_magliaso\`: `data\` = downloads, `work\` = intermediate results, `venv\` = Python 3.13 with CUDA torch. The level is written to `%LOCALAPPDATA%\BeamNG\BeamNG.drive\current\levels\magliaso_pura`.

## Technical notes by version

What each version changed in the pipeline and which scripts do it, newest first. The player-facing summary is in [`CHANGELOG.md`](../CHANGELOG.md).

### Version 2.8: the build and the release

v2.8 is built from scratch, like v2.4, with every step that came after v2.4 inside the build: `build_level.py` runs
the finishing steps of `build_level.FINISH` on the level folder after the stages (the table under
[Start here](#start-here)). Up to v2.7 they were patch scripts on the previous zip; the v2.8 ones were first written
that way too, and are now functions of the modules they belong to. Their order:

| | Step | Why there |
|---|---|---|
| 1-6 | `optimize`, `grass`, `unpaved`, `markings`, `far_trees`, `signs` | the steps of v2.5 to v2.7, in the order of their releases (the paint follows the flattened dirt tracks) |
| 7 | `paved_edges` | it changes the terrain heights: first of the v2.8 steps, so that everything placed after it stands on the v2.8 ground (placed on the v2.7 ground, 693 of the new lamps and 383 of the wooden poles would stand more than 5 cm under it) |
| 8 | `wall_fill` | the grass over low walls from the terrain heights of 7 |
| 8b | `wall_doubles` | no wall face drawn twice (`walls.double_faces_step`): a stone face of a road mesh in the plane of a wall, a wall face in the plane of another, goes; before the objects that keep clear of the walls |
| 9 | `understory` | the forest floor layers and their verge twins, the undergrowth GroundCover; it could swap with 8 |
| 10-15 | `lamps`, `roadside`, `catenary`, `signs_more`, `lake`, `house_details` | objects on the ground of 7; the delineators and poles keep clear of the lamps (11 after 10), the downpipes reach the ground of 7 |

The steps read the level and the files of `dati/`: `build_level.py` sets `MAGLIASO_OSM_PINNED=1`, so that `osm.py`
reads the extract `dati/osm_area.json.gz` even where `download_osm.py` has fetched a newer one. `package.py` prints a
digest of the zip's contents: the names, sizes and CRC-32 of its entries, with the persistent ids left out of the
`.json` entries (`bng.pid` draws them at random) and not the dates. Two builds of the same commit on GitHub give the
same digest; on Windows a few text plates are drawn in another font (`signs_ch._font`).

The steps keep clear of each other as they run: the lamps keep 0.5 m from the roofs (the gutters and downpipes of
`house_details` hang there) and off the railway, the wooden pole lines end where a cable would pass a lamp or a house,
the signs keep clear of the lamps, delineators, wooden poles and catenary masts. The catenary masts and the house
details do not look at the lamps and posts, which do not come close to them. `v28_check.py` measures it all
(`verifica/v2.8/build/`).

Also in v2.8, in the stages of the build:
- **Guard rails from the game** (`guardrail_mesh.py`, `fences.py`): the W-beam guard rails are the models of the
  game's Italy level (`italy_guardrails_basic`, 3 m, one every 2.8 m along a run, with the end pieces
  `italy_guardrails_basic_end_cw`/`_ccw`), placed as forest items with the run's slope, beam towards the road. The
  game's own collision mesh replaces the pipeline's meshes, whose collisions were broken. The two materials only the
  Italy level defines are copied into the level (`dati/italy_guardrail_materials.json`); the checks
  (`check_level.py`), the canopy, the lamps and the paved edges see the modules as solids (`guardrail_mesh.module_faces`).
- **Street lamps lit at night** (`props.lamp_light`, `lamps.py`): every lamp's light (since v3.1 a SpotLight aimed at the road as in Italy, before a PointLight of 14 m that lit only under the lamp), those of the cantonal road
  and of the villages, is off by day and lit by the game at night (`nightLight`); no shadows.
- **Windows lit at night** (`bld_textures.emissive`, `facades.lit_window`, `buildings_mesh.NIGHT`): the glass of the
  openings has an emissive map (`t_bld_openings_e.color.png`, 1024 x 512); a share of the windows with glass that shows
  (35 %, shops 70 %, ribbon windows 25 %, chosen by their position) is in the material `bld_openings_lit`
  (`instanceEmissive`), and the building TSStatics have `nightEmissive`: the game sets their instance colour to a warm
  light after sunset and to black by day. No light source is added.
- **No backfill behind the walls** (`walls.carve_terrain`): the terrain vertices around a wall drop to its foot only on
  its low side and inside its footprint; on the high side they keep the ground (raised to 5 cm under the highest ground
  beside the wall, which the DTM smears into a slope). The terrain square across a retaining wall rises within one
  terrain step, inside the wall and as a short bank of earth at its foot. The mesh that covered the trench behind
  every retaining wall (`build_backfill`, 1.1 million triangles on 78 ha in the build test of fe1e5c6) is gone: in the
  game it showed as flat, pale facets with stepped edges, holes and loose pieces whatever its normals and material.
  Beside a road the road's carve still keeps the terrain under the asphalt (`build_terrain`: nothing raises it there).
- **River water cut at the banks** (`rivers.write`): the water is written once the terrain is final, on a 1.5 m mesh,
  and cut to where it stands more than 6 cm over the terrain. Along the Magliasina a fifth of the water was under the
  banks and much of the rest within centimetres of the ground, so it showed through the terrain in triangles; on the
  v2.8 chain zip the cut leaves 22.9 of 30.1 ha of river water.
- `.github/workflows/v28_build_test.yml` (*v2.8 build test*): builds the level from scratch on a GitHub server, runs
  `check_level.py` and `drive_test.py`, packages it and uploads the zip, the reports of the finishing steps, the build
  log, the digest and the check results as an artifact. Nothing is published.
- `.github/workflows/release_v2.8.yml` (*Release v2.8*): started by hand, only after the test of the whole zip in the
  game (`verifica/v2.8/final_test_plan.md`, `run_v28_screenshots.ps1`, `v28_tour.py`); it refuses to run while
  `RELEASE_v2.8.md` is still the draft or if the v2.8 release exists, builds the zip as above, stops if its digest is
  not the one given as *tested_digest* (the zip tested in the game), and publishes it with `RELEASE_v2.8.md`.
- `.github/workflows/final_build_test.yml` (*final build test*): the same build as *v2.8 build test*, plus `doubles.py`
  (what the level has twice), with all the fixes of the first tests; its zip (run 38085677584) is the one tested in the
  game (`verifica/v2.8/ingame_test_report.md`) and released.
- `.github/workflows/release_v2.8_tested.yml` (*Release v2.8 (tested zip)*): publishes the zip of a *final build test*
  run as it is, after checking its md5 against the tested one; this is how v2.8 was released. `release_notes.yml`
  updates the notes of a published release from its `RELEASE_vX.Y.md`.

### Version 2.8: road markings from standard pieces

- `markings_std.py`, called by `markings_net.build` in the finishing step `markings` with the AI roads of the level:
  the cleaned paint of `markings_clean.py` only tells what is painted where. Every line is located on the AI road it
  follows (station s, offset t); on one road the lines of one colour at the same offset are one line, placed on a lane
  line (lanes from OSM `lanes`, else the count of 1-4 that explains the traced lines best) or at one inset from the
  edge (it follows the width), other paint inside the road is left out. Dashed stretches: one dash and period of the
  dataset and one phase; solid ones joined across 4 m. Crossings: the standard yellow crossing square to the road
  across the carriageway. Bars: stop and give-way lines square to the road, hatched areas (three bars at least) at
  one angle, length and spacing; bars along a laid line are dropped. Arrows: the arrow of the dataset (six, scaled
  to 3 / 5 / 7.5 m, either way) with the best overlap (IoU ≥ 0.42) with the traced blob, in the middle of its lane;
  letters, convex blobs and fragments are left out.
- The dataset `dati/road_marking_templates.json` is written by `python markings_std.py --templates`.
- `check_level.py`: walls of a `doubleSided` building material are not counted as turned inwards.

### Version 2.8: the ground behind the walls

The terrain is a 1.5 m grid and cannot hold a step inside a 0.3 m wall. Up to the build test of fe1e5c6
`walls.carve_terrain` lowered every terrain vertex whose triangles touch a wall to its foot and `walls.build_backfill`
covered the trench behind the retaining walls with a mesh; now the vertices on the high side keep the ground and there
is no backfill (above). `build_level.py --finish wall_fill` (`walls.wall_fill_step`) only takes the game's grass off the
terrain vertices of the squares a wall passes through from which the tallest grass (`groundcover.py`, 0.8 m) would
reach over the wall top (`terrain.VERGE`: the same material without grass, as along the roads since v2.4).

### Version 2.8: paved edges flush with the ground

The build carves the terrain 0.1 m under the lowest road face within one terrain step of every vertex
(`network_mesh.carve_tile`), so that it stays under the road whatever the grade. Beside a road with nothing at its
edge this leaves the asphalt standing on the ground like a slab, with a trench beside it. The dirt and gravel tracks
were laid flush in v2.7 (`network_mesh.unpaved_step`); `build_level.py --finish paved_edges` (`network_mesh.paved_edges_step`) raises the
terrain to the paved surfaces (asphalt, setts, cobbles, pavements, yards) with `network_mesh.unpaved_step` (its materials,
deepest drop and keep-out cells are parameters now; called without them it does what it did in v2.7, checked on the
v2.6 zip: the same terrain and road shapes as the v2.7 release):
- the terrain within 1.5 m of a paved top face raised to 4 cm under its height (fading back to the ground at 4.5 m,
  only where the ground is lower, not where it lies more than 1 m under the road: an embankment or a bridge stays),
  never over a road face;
- the faces themselves stay as they are. The first version of the patch also lowered the outer edges onto the
  raised terrain by up to 8 cm, as `network_mesh.unpaved_step` does for the tracks: `check_level.py` did not change, but
  `drive_test.py` counted 41 % more hard knocks on the main roads and 64 % more on the minor ones (the last strip of a
  road tilts, by a different amount at every edge vertex, under the wheels of a car);
- the paved paths are left out: the drive test runs its car along them with the wheels on the ground beside them;
- nothing within 2 m of a guard rail, a fence, a wall (and the backfill behind it), a building, the railway or a
  bridge parapet (1 m cells around the outlines of their meshes: 5.7 km² in all): there the step is a real one,
  an embankment behind a guard rail, a kerb against a wall, a plinth. The faces there raise no terrain, and the
  terrain vertices there stay as they were (`network_mesh.unpaved_step` puts them back after the raise). The first merged
  version only left the faces there out: the faces farther off still raised the terrain in the zone through their
  4.5 m fade, 499,255 vertices, against the walls (106,348 within 0.75 m, 16,518 of them by over 0.3 m), fences
  (median 0.33 m) and houses, up to 0.99 m.
On v2.7: 1.24 million terrain vertices raised (median 0.13 m), none in the keep-out zones, no face changed. The outer
edges out of the keep-out zones (443 of the 973 km of edges of these surfaces) stand 7 cm over the ground 0.3 m beyond
them instead of 21 cm (median; 90th percentile 14 instead of 46 cm; over 15 cm: 8.3 % instead of 74 %); the terrain
over the faces inside the edges as in v2.7 (0.006 % of the points, 0.004 % in v2.7). Nothing is added: only the
terrain file changes.
Checked without the game with `paved_tour.py` (`render3d.py` before and after at three places, a driver on the road
and a low view along the edge; the terrain raised by the first version and now beside a fence, a wall and a house,
`keep_sites` and `keep_map`): `verifica/v2.8/paved_edges/`; in the game: `run_paved_screenshots.ps1`.

### Version 2.8: warning and parking signs nobody mapped

v2.7 put up the signs mapped one by one in OpenStreetMap and those the regulation OSM records implies
(`signs_net.py`, `signs_net.signs_step`); a Swiss road also has warning and parking signs nobody maps (issue #21).
`signs_more.py` places them by the rules (OSStr art. 3-4 and 103: a danger signal 150-250 m before the danger outside
the villages, up to 50 m inside), only on the Swiss side, not where v2.7 has the same signal within 60 m for the same
traffic:
- **curves** (1.01 / 1.02): on the main roads (OSM primary, secondary, tertiary, trunk) outside the villages (a mapped
  limit of 60 or more, or none and fewer than 6 buildings of the Federal Register within 45 m, as `lamps.lamps_step`),
  150 m before a curve under 60 m of radius turning more than 45 degrees that comes after 150 m of nearly straight road
  (radius over 200 m) for the traffic going that way: an unexpected curve, not every bend of a mountain road (16
  planned, 5 on roads the map builds). Sharp curves less than 200 m apart are one winding stretch: 1.03 / 1.04
  (double curve, first to the right / left), its length under it (5.03) where over 300 m;
- **level crossings** (1.15 with barriers, 1.16 without, from `crossing:barrier`): both ways on every road over a
  `railway=level_crossing` node, 150 m before it outside the villages, 50 m inside, less where a junction comes first,
  none closer than 20 m;
- the **hazards OSM records on a road** (`hazard=falling_rocks` 1.13, `animal_crossing` 1.24, `school_zone` 1.23,
  `road_narrows` 1.07): at both ends of the way, its length under it where over 100 m (on the Swiss side only falling
  rocks so far: the lake road at Magliaso, Caslano);
- **parking** (4.17): at the entrance of the public car parks (OSM `access` public, customers or permissive, 300 m²
  or 10 places; with no access recorded 1000 m² or 40 places, else most likely the car park of a block of flats; a
  `parking_entrance` node), where the drive into it leaves a road, for the traffic that has it on its right.
`signs_ch.py` draws the new signals (1.03, 1.04, 1.13, 1.15, 1.16, 1.23, 1.24) like the others, from shapes, no image.
`build_level.py --finish signs_more` (`signs_more.signs_more_step`) puts them up as `signs_net.signs_step` does (a grey pole beside the
carriageway, on the right of the traffic that reads it, on free ground, not within 0.45 m of a pole already there) in
a new shape (`props_signs_v28.dae`, collision like the other poles) with its own materials file for the plates v2.7
does not have; a sign within 10 m of one the same traffic already reads goes 12 m back. On v2.7: 151 planned, 80 put
up (54 parking, 10 + 8 level crossings, 5 curves, 3 falling rocks), 70 on roads the map does not build, 1 with no
room; 9 new textures of 256 px or less. Checked without the game: `verifica/v2.8/signs/`; in the game:
`run_signs_more_screenshots.ps1`. Direction signs are not drawn: the data in the repository have the communes, not
the villages they merged (Tresa, Lema, Alto Malcantone), so a sign would name the wrong place; swissNAMES3D would give
them.

### Version 2.8: piers and boats on the lake

Up to v2.7 the shore of the Lake of Lugano had no pier: the lidos, the boat clubs and the landing stages ended at
the water. `build_level.py --finish lake` (`water.lake_step`) builds every pier OpenStreetMap maps on the Swiss side
(`man_made=pier`, lines and areas) over the water as the level has it (the WaterBlocks `LagoDiLugano`, 270.48 m):
- fixed piers (no `floating`): a plank deck 0.75 m over the water, beams 0.22 m deep, square wooden posts every 3 m on
  both sides down into the lake bed; floating ones (`floating=yes`): a deck 0.40 m over the water on dark pontoons
  reaching 0.30 m under it, steel guide piles every 12 m, alternate sides, 1.6 m over the water; 2.0 / 2.4 m wide
  where OSM has no `width`. The planks are a texture drawn by the script (`t_pier_planks_b.color.png`, boards
  across the pier);
- a pier mapped from the shore starts where the bank drops under the deck (the part on land is a path or a lawn
  already); two piers mapped on land are left out;
- boats at the piers where boats moor (a `mooring` tag, or a floating pier of 40 m or more): one every 3 m on both
  sides, bow to the pier, a quarter of the berths empty, only where the water is 0.6 m deep or more under the whole
  boat and nothing else stands: motor boats under a cover (blue, grey or beige) or open with an outboard, and sailing
  boats with a cabin and a mast, 4.5-8 m long, low-poly, plain colours; the same every build (seeded by the pier's
  OSM id);
- meshes in 512 m tiles in `MissionGroup/props/lake`, with collision; piers drawn up to 600 m, boats up to 400 m.
On v2.7: 23 piers (12 fixed, 11 floating, 954 m), 137 boats, 15,291 triangles and 2.5 MB in 16 shapes. Nothing on
the Italian side. `render3d.py` knows the colours of the new materials. Checked without the game:
`verifica/v2.8/lake/`; in the game: `run_lake_screenshots.ps1`. Not done: mooring buoys and the boats at them,
stone shores, slipways (no data for the first two; the slipways are few).

### Version 2.8: gutters, downpipes, aerials, dishes, solar panels

The buildings of the level are the swissBUILDINGS3D roofs and walls (`buildings.py`) with the windows, doors and
balconies drawn on the façades: no gutter, no downpipe, nothing on the roofs. `build_level.py --finish house_details` (`buildings_mesh.house_details_step`) adds them from the building meshes of the level and the Federal Register
(`dati/gwr_area.json.gz`), by rules (no open data has them):
- gutters along the eaves of every pitched roof: the boundary edges of the roof faces that are level (within 5 cm)
  and lower than the roof beside them, chained into runs and joined where they run on straight; a channel 12 cm
  wide and 10 cm deep just outside the wall, zinc grey or (a third of the roofs) copper, the same for a whole roof;
- downpipes (8 cm square, down to the ground) at both ends of the runs of eaves of 4 m or more, the longest runs
  first, 4 a roof at most;
- on the roofs of the houses (GWR residential categories): a TV aerial (a mast and two cross-arms) on the ridge of
  30 % of those built before 1991, a satellite dish on 20 % (turned to the satellites over the equator at 13 degrees
  east), solar panels on 20 % of those with a roof face turned within 50 degrees of south of 12 m² or more (a
  rectangle of panels 0.5 m inside the face, 10 cm over it, a texture drawn here); which house gets what is the same
  every build (a hash of its EGID);
- meshes in `MissionGroup/buildings/details`, no collision: gutters, downpipes, aerials and dishes in 512 m tiles
  drawn up to 450 m, the panels in 1024 m tiles up to 1100 m. The game measures the drawing distance from the centre
  of a shape, so the draw distance is over the radius of a tile (the details of a house are there when the camera
  is near it); the tiles are not smaller, so that they add few objects to the level (tried: 256 m tiles, 813
  objects).
On v2.7: 7,212 houses; 305 km of gutters, 38,407 downpipes, 1,903 aerials, 1,483 dishes, 398 roofs with panels
(16,151 m²); 547,354 triangles in 263 shapes. Checked without the game: `verifica/v2.8/houses/`; in the game:
`run_houses_screenshots.ps1`, with the frame rate and memory (the map is at about 12 GB, #31).

### Version 2.8: the railway's overhead line

`railway.py` builds the tracks from swissTLM3D but not the catenary ("its masts are not in the data", issue #21).
`build_level.py --finish catenary` (`railway.catenary_step`) adds it on the tracks as the level has them:
- the axes: the centre of the top of every sleeper box of the railway meshes (the duplicated sleepers of
  overlapping lines removed), its length telling the gauge (1.90 m FLP, 2.60 m SBB); chained 1 m apart (the
  released level has a sleeper every metre), the chains joined across the level crossings (no sleepers there) up to
  30 m; electrified: a chain most of whose points lie within 4 m of an OpenStreetMap railway tagged
  electrified=contact_line (the extract in `dati/`); where OSM has no track there, the metre gauge. The first
  version electrified the standard-gauge chains of 400 m or more as the SBB line: they are yards and spurs of the
  industrial zones, electrified=no in OSM;
- a steel mast every 50 m (30 m in bends under 150 m of radius, 40 m under 400 m), 2.6 m (FLP) or 3.1 m (SBB) from the
  axis on the outside of the bend or the other side, not on a carriageway, in a building or on a wall, not within 2 m
  of another track's axis; 7.2 m over the rails, a cantilever to over the track;
- the contact wire 5.5 m over the rails, staggered ±0.2 m, under a messenger wire from 6.7 m at the masts down to
  0.35 m over the contact wire mid-span, droppers every 9 m; no wires over a gap of more than 75 m between masts;
- meshes in 512 m tiles in the railway group: the masts with collision (drawn up to 800 m), the wires without (up to
  400 m), materials in `art/shapes/railway/catenary.materials.json`.
On v2.7: 11,504 sleepers, 35 chains, 8.1 km electrified (the FLP and 0.6 km of standard gauge), 168 masts (median span 50 m),
4 gaps without wires.
Checked without the game: `verifica/v2.8/catenary/`; in the game: `run_catenary_screenshots.ps1`.

### Version 2.8: delineators and wooden pole lines

`build_level.py --finish roadside` (`poles.roadside_step`), by a rule (no open data), outside the villages of
`lamps.lamps_step` and away from the panoramas' route:
- **delineators** on the AI roads of drivability ≥ 0.9 (swissTLM3D roads of 6 m and more), on both sides, every 50 m,
  every 25 m in bends under 300 m of radius and 12.5 m under 100 m; 0.5 m beyond the carriageway edge on ground within
  0.6 m of its height; not where a guard rail, fence, wall, building, the railway or another road is, not within 12 m
  of another road's axis. The post of props.py (white, black band towards the road, 1 m high), pipeline meshes in 384 m tiles
  (`art/shapes/props/roadside_*.dae`) drawn up to 300 m, without collision (a plastic post a car knocks over). On v2.7:
  499;
- **wooden pole lines** on the roads of drivability 0.5-0.8 (3 and 4 m) with a building within 60 m, on one side,
  every 45 m, 1.5 m beyond the edge, only lines of 4 poles or more: the game's `electric_pole_wood_old_01.dae`
  (10.05 m at scale 1, from the cantonal road's poles) at 0.85, with collision; a cable from the top of a pole to the
  next (0.25 m under the top, sagging by 1.5 % of the span, `mp_cable` in `roadside.materials.json`). The attachment
  points of the game model are not known without the game: the cable starts at the pole's axis. A line ends where its
  cable would pass within 1 m of a street lamp (those of `lamps.lamps_step`, which runs before) or a roof, and goes on
  from the next pole if 4 are left; no pole on the railway. On v2.7: 591 poles, 471 spans.

`render3d.py` draws the game models it cannot load as posts of their known height (`POST_HEIGHT`). Checked without
the game: `verifica/v2.8/roadside/`; in the game: `run_roadside_screenshots.ps1`.

### Version 3.1: a wild wood

Up to v3.0.40 the woods had one GroundCover of low bushes (at most 600 within 60 m, about one shrub per 30 m2 of
forest floor) on a bare floor. A wood of the Malcantone left to itself is layered: the chestnut coppice (the old
selve) up to about 900-1000 m, the beech wood above; under the crowns a field layer of bracken and ferns, a shrub layer
of hazel, holly, young beech, oak and birch and brambles, dead wood (fallen trunks, heaps of branches, the stumps of
the coppice) and gneiss stones; the undergrowth is thin in the shade and thick where light reaches the ground: the
mantle along the edge of the wood (meadows, roads, yards) and the gaps of the canopy.

`understory.understory_step` now also:
- puts the forest floor vertices in the light on the twins `ForestFloorLight` and `ForestFloor2Light` (the same
  textures): within `EDGE_M` = 10 m of the edge of the wood (any other layer, the verge twins included, openings
  smaller than 400 m2 not counted) or with no tree trunk within `GAP_M` = 9 m (and one within 30 m). On v3.0.40: 9.7
  million edge and 3.2 million gap vertices of 39.8 million forest floor vertices (12.9 million moved to the light
  twins), 85 s for the whole step;
- writes the undergrowth as GroundCovers (`groundcover.UNDERSTORY_COVERS`): three covers, each one GroundCover per
  forest floor layer (shade rows on ForestFloor and ForestFloor2, light rows on their twins), at most 8 Types each
  (Torque3D's `MAX_COVERTYPES`; the game's levels never have more), every type between the elevations of its belt
  (`CHESTNUT_TOP` = 950 m):

| GroundCover | Radius (fade from) | Models (vanilla, all with their imposters) | Plants per m2 at 500 m, shade / light | maxElements per layer, shade / light |
|---|---|---|---|---|
| `understory_ferns_<layer>` | 45 m (30) | ECA `lush_ferns_01_a/_b`, `_02_a/_b` | 0.10 / 0.32 (0.025 in the shade of the beech wood) | 380 / 790 |
| `understory_<layer>` | 60 m (40) | hazel (`tree_beech_bush_d`), holly (Italy `holm_oak_bush`, below 950 m), young beech, oak, birch (`tree_beech_bush_a/b/c`, `tree_oak_bush_a`, `tree_aspen_bush_a/b`), brambles (Italy `scraggly_bush` at 0.35-0.48, `generibush_small`), `fluffy_bush` | 0.030 / 0.090 | 370 / 880 |
| `understory_deadwood_<layer>` | 80 m (55) | shade: fallen beech (`tree_beech_dead_b`, 10 m, slopes up to 4 deg), trunks (`tree_beech_dead_a`, 6 deg), dead branches (`fir_dead_branches`), stumps (`tree_douglasfir_chopped`), stones (`eca_rock_small_2/_3` up to 1.5 m); light: small stones only | 0.008 / 0.003 | 140 / 50 |

  Nothing has collision. In the light (from the verge twins, 1.5 m or more from a road mesh) no stumps, stones at
  most scale 1, and no model reaches more than `LIGHT_REACH` = 1.3 m from its foot at its largest scale
  (`groundcover.check_light_reach`, from the boxes in `dati/asset_bounds.json`; the step stops otherwise): the big
  clumps, the big stones and the fallen trees only in the shade. A GroundCover stands its shapes upright, so the long
  trunks only on nearly flat ground. The density is `groundcover.density`: maxElements over the square of the radius,
  each a type drawn by probability among the cover's types and kept only within its elevation and slope, a clump of
  plants; the step's report gives it with the most plants one GroundCover can hold (`max_plants`);
- adds the material definitions the models need and the level lacks (`art/shapes/groundcover/understory.materials.json`
  from `dati/understory_materials.json`, taken once from the game: the ferns' `forest_vegetation` is not defined in
  East Coast USA, it is driver_training's).

No collision, no shadows, nothing stored per plant (the GroundCovers place them around the camera as it moves).

### Version 2.8: undergrowth and a darker forest floor

`build_level.py --finish understory` (`understory.understory_step`):
- the base textures of ForestFloor and ForestFloor2 (`art/terrains/t_base_forestfloor*_b.png`, the colour measured
  by `terrain_colors.py` on the forest edges in the panoramas, 102, 98, 67) scaled to `FLOOR` (62, 66, 42), their noise
  kept; the backfill behind the walls in the woods uses the same textures and follows;
- a GroundCover `understory` (`groundcover.understory_object`): the bush models the level already uses
  (`generibush`, `fluffy_bush` of Italy, `tree_beech_bush_c`, `tree_oak_bush_b` of East Coast USA, scaled to
  0.6-1.5 m) on the two forest floor layers, within 60 m of the camera (fading from 40 m), at most 600 elements of 1-2
  shrubs, no collision, no shadows;
- the forest floor vertices of the terrain squares under a face of the road surfaces, walls (with the backfill),
  buildings or railway, and one square around them, go to new terrain materials `ForestFloorVerge` and
  `ForestFloor2Verge` (copies of the forest ones, the same textures) without the undergrowth: 980,953 of 26.1
  million forest floor vertices. Terrain heights unchanged.

No fern among the game models the level already uses (verified in the game); the undergrowth is low bushes.
Checked without the game: `verifica/v2.8/understory/` (`render3d.py` draws the ground in the median colour of its
layer's base texture, not the GroundCover). In the game: `run_understory_screenshots.ps1`.

### Version 2.8: street lamps in the villages

There are no open data on street lamps: `build_level.py --finish lamps` (`lamps.lamps_step`)
places them by a rule. A point of a road of the AI network is in a village where at least 6 existing buildings of the
Federal Register (`dati/gwr_area.json.gz`, at least 30 m²) stand within 45 m. There a lamp every 30 m, 0.6 m beyond
the edge of the carriageway (the `mp_road_*` faces), on the side of the previous lamp where it can stand: on a
pavement, a yard or the ground within 0.6 m of the height of the road edge, not on a carriageway, within 0.5 m of a
roof (the gutters and downpipes of `buildings_mesh.house_details_step` hang there), on a wall or on the railway, 1 m clear of
furniture, sign poles, guard rails, fences and trunks, 9 m from the axis of another road (a junction) and 18 m from any
other lamp. None along the panoramas' route (the cantonal road), where the lamps are
the measured ones. The model is the one of those lamps (`italy_light_single.dae` of the game's Italy level,
referred to), arm towards the road. On v2.7: 1,758 new lamps; rejected tries are counted in the report (most in the
old towns: a wall or a building at the edge of the road).

The lights: `props.py` puts a PointLight under every lamp head since v2.4, but the release builds take the cantonal
road's objects from the v1.1 zip (`carryover.py`), so no release had them. The step adds them to the 73 lamps of
v2.7 (the head 1.2 m along the arm and 8.75 m up at scale 1, the median of `dati/lamps.json`) and to every new lamp:
about 1,850 lights in all (`props.lamp_light`: no shadows, off by day, lit by the game at night with `nightLight`),
whose cost in the game is to be measured (`run_lamps_screenshots.ps1` takes the views by day and at night with the
frame rate and the peak memory).

### Version 2.7: far trees

Since v2.3 `vegetation.thin` keeps every tree only within 30 m of a road and 5 m of a path; farther out one tree per
11–17 m cell, beyond 100 m one per cell of a grid coarse enough for `CAP`: seen from the valley the slopes looked bald.
The trees it leaves out now come back as **far trees** (`far_trees.py`): three drawn models (a round and a narrow
broad-leaved crown, a fir; about 150 triangles of cut-out leaf and needle cards around a trunk, textures drawn, no
photos) in three shades each, the shade being the measured orthophoto colour of the tree (terciles of brightness per
kind, median colour made more saturated and darker: `SATURATION`, `VALUE`). Each DAE has two detail levels: the mesh
above `MESH_PX` pixels on screen (within about 10 m of the camera; in the first in-game test 600 px still drew the mesh
150 m away at 1440p, 8000 px 8 m; now 5000 px) and an **imposter** below it: an empty node `bb_autobillboard<size>` beside `start01` with
its `BB::` settings as FCOLLADA user properties (`bng.MeshBuilder.write_dae(billboard=...)`), from which the game renders
8 pictures of the mesh around it and draws every tree as one camera-facing quad, batched per forest cell. The last
detail level is never culled, so the far trees stay visible at any distance. Far trees are never near a road, so from
the roads they are always quads; the vanilla trees near the roads are the same as before.

The leaves have no colour texture: each leaf material is its shade as `baseColorFactor` times a vertex colour per
card, cut out by a drawn `opacityMap` (`*_o.data.dds`, BC1 with mipmaps, `far_trees.write_dds`; the game rejects
uncompressed DDS). With a colour texture, png or dds, the game baked the imposters pale grey: it bakes them at load
before the texture is there, and keeps them in its cache. Without an `opacityMap` it ignores the alpha of the colour
texture, so the leaf cards were drawn as full squares.
In game (round 6, BeamNG 0.39.4 at 1440p) the far trees on a cold load are dark green, within the range of the
vanilla trees beside them; 3-6 % fewer fps, about 20 s longer load, about 1 GB more memory. The mesh itself, seen
only within about 12 m of a far tree (never from a road), renders much darker than its imposter: near-black leaves.

No far tree has its crown within 0.5 m of a path; `canopy.py` treats them like the other trees (`far_fir_*` are conifers).
`optimize_level.py` leaves shapes with an imposter as they are. `build_level.py --finish far_trees` (`far_trees.far_trees_step`)
adds them to a built zip: the measured trees more than 33 m from a road surface and 8 m from a path surface of the zip,
with no forest item within 1 m.

### Version 2.6: grass

`groundcover.py` no longer draws its own grass atlas (in the game it showed as dark opaque cards: the material had no
opacity map). The meadows (`Grass` layer) and gardens (`GardenGrass`) use the game's own textures in
`/assets/materials/foliage` (referenced, not copied), under materials of this level (`mp_gc_grass_short`,
`mp_gc_grass_long`, `mp_gc_flowers`), with the billboard rectangles and sizes of the game's Italy level:

| GroundCover | Texture | Radius (fade from) | Clumps at most |
|---|---|---|---|
| `grass_close` | short grass | 50 m (30 m) | 160,000 |
| `grass_mid` | short grass | 120 m (80 m) | 150,000 |
| `grass_far` | long grass | 120 m (80 m) | 150,000 |
| `flowers` | meadow flowers, meadows only | 50 m (30 m) | 30,000 |

`build_level.py --finish grass` (`groundcover.grass_step`) puts it into a built level. In the game: 72–111 fps at the test points.

### Version 2.5: performance (measured in the game)

The v2.4 level, tried in BeamNG.drive 0.39.4 on a PC with 16 GB of RAM (RTX 4070, Ryzen 7 7800X3D): 215 s to load
(371 s through BeamMP), then the game wanted more memory than the PC had free (paging, more than 10 minutes on the
loading screen, the whole PC lagging). Partial levels, loaded with an FPS and memory probe (game memory at the peak):

| Level | Game memory | FPS (3 spawns) |
|---|---|---|
| terrain + forest only | 7.1 GB | 100–140 |
| v2.5 without the road surfaces | 10.8 GB | 90–128 |
| v2.5 without the forest | 11.0 GB | 112–125 |
| v2.5 without the terrain | 10.6 GB | 100–125 |
| v2.5 complete | ~12 GB | 82–109 |

The meshes cost about 300 bytes of game memory per triangle, with or without collision; the forest about 0.7 GB, the
8192 × 8192 terrain 1–1.5 GB; the size of the terrain texture arrays makes no measurable difference.

`optimize_level.py` turns a built level (folder or zip) into a lighter one with the same geometry:
- **tiles merged 3 × 3** (128 m → 384 m) per group, with the same collision and decal type: 7916 → 2188 objects;
- **shared vertices** (`bng.weld_corners`, now done by every build in `MeshBuilder.write_dae`): the meshes were
  triangle soups; 38.2 → 19.7 million vertices, positions and texture coordinates unchanged;
- **road strips** (`mesh_strips.py`): skirts and kerb faces along straight runs in fewer quads, within 4 mm
  (checked both ways for every piece): 15.9 → 15.3 million triangles;
- **detail size by distance**: guard rails disappear beyond about 600 m, fences 400 m, markings 500 m, walls
  1.2 km, vineyards 1 km, buildings and roads 3 km (they were drawn up to 12 km);
- terrain base textures at 1024 px (`terrain.BASE_TEX`), sun shadows up to 800 m instead of 1600.

Result: 60 s to load with the game's converted shapes in its cache (about 145 s the first time), 82–128 fps at the
spawns. With other programs open (Discord, a browser, ...) the PC is still at its memory limit: the game peaks at about 12 GB.

### Version 2.4: houses from every side, Magliaso roundabout, OSM surfaces and more realism

- **Wall facing** (`buildings_mesh.py`: `orient`, `soffits`): the game draws only one
  side. The facing of each wall is decided with two nearly horizontal rays starting just in front of
  the wall: if they cross the building's surfaces an odd number of times the wall faces inwards and is
  flipped (previously the building centre was used, which is wrong for L- and U-shaped buildings,
  courtyard buildings and rows of houses). Where the rays can't decide (open shells of the 3D survey) the
  wall is double-sided (v2.8: every wall, plinth and photo facade is drawn from both sides by its material,
  `WALL_TWO_SIDED`, and `undecided_walls` is gone). Under every roof pitch that overhangs the footprint there is a soffit, 3 cm below the pitch.
  `bng.MeshBuilder.orient_closed` turns the solids of walls, fences, guardrails, poles and tracks outwards.
  `render3d.py` draws a single side like the game (double only for `doubleSided` materials).
  New check `building_walls_inward_share` in `check_level.py`: a point 0.3 m in front of the wall
  inside a footprint and the one behind outside = wall facing inwards.
- **Walls that the panoramas see as pavement** (`markings_state.py --walls`, `walls.py`): the survey's walls on
  roads, pavements and islands where the panorama segmentation (multi-view vote, `band_votes`) sees road
  or pavement for at least 70 % of at least 30 votes are brought flush with the pavement, or removed if the
  ground around them is flat. This is the block that stuck out at the junction of the Magliaso
  roundabout. The small pieces of pavement on the islands removed in 2022 are carriageway
  (`removed_sidewalks`).
- **Surfaces from OpenStreetMap** (`osm_surface.py`, `network_mesh.Network.assign_surfaces`): every swissTLM3D
  line takes the category (asphalt, gravel, dirt, setts, cobblestones) of the OSM ways running
  beside it, where they are tagged (`surface`, for tracks `tracktype`), otherwise its own (`BELAGSART`).
  The road polygons of the survey are split among the lines and ways they contain, on a 1 m grid (the
  nearest way relative to its half-width wins; pieces under 25 m² are merged into the rest).
  OSM areas with a surface (car parks, squares) pass it on to the yards beneath them. Materials for
  carriageway, yard and trail with the GRAVEL, DIRT and COBBLESTONE ground types; procedural textures
  (`surface_textures.py`) with the median colour of the 10 cm orthophoto along the OSM ways of that surface.
  A polygon's facets (`road_mesh.split_by_surface`) are computed on its whole piece and then cut into
  the surface zones, so asphalt and gravel of the same polygon sit at the same heights; a small facet
  piece under 3 m² enclosed inside another one goes over to it (`MIN_PIECE`), but not one on the edge of
  the 128 m block, which continues at its own height in the neighbouring block.
- **Grass and flowers** (`groundcover.py`): a GroundCover object (written as in the game's levels, one
  `Types` element per type) with billboard tufts (2 triangles) from a drawn atlas, on `Grass` and `GardenGrass`,
  40,000 elements within 50 m; meadows within one terrain square of the roads have a twin terrain layer
  without grass (`terrain.VERGE`), so the tufts don't poke through the roads.
- **Palms** (`palms.py`): a drawn Trachycarpus model; a quarter of the measured trees 3–9 m tall with
  a crown up to 6 m in gardens within 400 m of the lake and below 320 m become palms (an estimate: the species
  can't be measured).
- **Vineyards** (`vineyards.py`): rows every 2.2 m in the survey's vineyards within 150 m of the network, in the
  direction of the rows in the orthophoto (structure tensor, measured once: `dati/vineyard_rows.json`) or
  along the contour lines; meshes in 128 m pieces with a level of detail that removes them beyond about one
  kilometre.
- **Rivers** (`rivers.py`): a semi-transparent water surface on the `corso_acqua` (watercourse) areas at least 2.5 m wide,
  at the height of the lowest bed within 3 m + 12 cm, under bridges too, not on fords or the lake. The
  terrain (1.5 m grid, smoother than the bed) drops 35 cm below the water inside those areas, except
  where it lies more than 1.5 m above the water (the steep banks of gorges that the surveyed area includes) and
  within 2.5 m of roads and trails at ground level: at a ford the wheels of a car on a 1 m wide
  trail rest on the ground beside it, which stays as it was.
- **Materials**: ambient occlusion maps for render, plinth and roofs (`bld_textures.py`), walls darker
  towards the ground in the vertex colours (`buildings_mesh.GROUND_AO`); light from the 68 triangulated street lamps
  (`props.py`, without shadows); haze 1.3e-4 up to 1000 m (previously 1.1e-4 up to 1200 m).

### Version 2.3: fixes after the first in-game tests

- **Walls between two roads at different heights** (`surface_fit.py`, `cross_bands`): a steep DTM band between two
  surfaces is a wall when it has cells both higher and lower than itself around it; the comparison is now made with
  the midpoint between the highest and the lowest value of the neighbouring band and not with the median, which for a
  wide, blurred wall falls on the side of the cell itself. In Magliaso the wall between the Strada Cantonale and Via
  Piscicoltura, lower down, was taken for a bump: the two roads became a single surface and the
  cantonal road dropped up to 2.2 m below the ground at the edge for about 60 m. Now each road has its own
  surface (largest deviation on the axis of the cantonal road from 1.70 m to 0.09 m). Along the corridor of the
  cantonal road only 6 bands change, all towards the real ground.
- **Forest thinning** (`vegetation.py`, `thin`): all measured trees remain within 30 m of the
  roads and 5 m of the trails (previously 150 m from the roads); up to 60 m and 100 m from the road the tallest in each
  11 m and 17 m cell, beyond that the tallest in each cell of a grid just wide enough to stay under
  `CAP`. Slopes crossed by hairpins, like the pass above Gravesano seen from the village, are no longer
  as dense as the whole forest and the game draws them faster.

### Version 2.2: street photo review, façades, guardrails and drivability

A systematic review of the whole map compared with street photos, used **only as a visual
reference**: no street photo goes into the level or the repository. Only measurements are taken
from the photos (the colour of a render, the colour of shutters, the presence of a guardrail, the material of a wall);
everything that can be seen is redrawn with original textures.

- **New roads** (`strade_extra.py`, `area.py`): the pass above Gravesano to Arosio, the Ponte Tresa–Caslano–Magliaso cantonal road and Via Torrazza ended at the edge of the map; now they are in the network with a 100 m corridor, and the street photo review covers them like the rest (1297 more panoramas, 477 downloaded and segmented).
- **Street photos of the whole area**: one panorama every 20 m of road kept locally for the review
  (7278). `sv_segment.py` segments them (Mask2Former, Mapillary Vistas) in the roadside band.
- **Photo/map review** (`sv_review.py`): for every place, orthophoto, panorama and map rendered from the
  same camera; the results are in `dati/qa_review.json` (`qa_log.py`) and, road by road, in
  `verifica/REVISIONE.md` (`review_report.py`).
- **Façades** (`facades.py`, `bld_textures.py`, `buildings_mesh.py`): windows with shutters, roller blinds or
  modern frames, doors, gates, garages, shop windows, church and barn windows, plinths and chimneys on
  every building, according to the category, period and floors in the Federal Register of Buildings (`download_gwr.py`,
  extract pinned in `dati/gwr_area.json.gz`). In the old towns swissBUILDINGS3D merges rows of houses into one
  block: the façades are cut at the boundaries of the official survey's houses and every house has its own
  record, floors, door and colour. Floors start from the ground on the street front.
  Shop windows where OpenStreetMap records a shop, bar or office (`dati/osm_pois.json.gz`). The render colour
  and shutter colour are measured in the panoramas (`sv_facades.py` →
  `dati/facade_colors.json`). Roofs in curved tiles, flat tiles, stone slabs, sheet metal or flat, with original textures.
- **Missing buildings** (`missing_buildings.py`): the official survey's buildings that
  swissBUILDINGS3D doesn't have (built after the 3D survey) are added with the height from the surface
  model or from the GWR floor count; demolished ones are removed. List in `dati/buildings_diff.json`.
- **Guardrails on the whole network** (`sv_guardrails.py` → `dati/guardrails_sv.json`, `guardrail_mesh.py`): the
  edges of every road projected into the segmented panoramas; there is a guardrail where the majority of the
  views show one. Built just outside the last face of the road, at the height of the edge.
- **Walls** (`walls.py`, `sv_walls.py` → `dati/wall_materials.json`): original stone,
  concrete and render textures; the material comes from the panoramas only where the photos are clear.
- **Bus stops and signs** (`props_osm.py`): the OSM stops with pole, yellow sign, timetable and,
  where there is one, a shelter.
- **Drivability** (`network_mesh.py`, `drive_test.py`): the surfaces are continuous between carriageway,
  pavements and yards and at junctions (the step is spread over 4 m in the gradient domain,
  the main carriageways stay fixed); the virtual drive test (quarter-car model, 640 km over
  the whole network) measures steps, lifted wheels, accelerations and holes before and after (`verifica/drive_test_v2.1.json`,
  `verifica/drive_test.json`).
- **Screenshots** of the level for the documentation (`screenshots.py`, rendered with the level's textures).

### Version 2.1: refinement against reality

A review of the v2.0 level compared with real sources: the 2024 SWISSIMAGE 10 cm orthophoto for the whole network, the swissTLM3D attributes that v2.0 didn't use, OpenStreetMap, the automatic checks over the whole map and 3D screenshots. Everything added has a source: no line, sign or object is placed because "there usually is one".

- **Vegetation out of the roads' clearance envelope** (`canopy.py`): not just the trunk but the whole crown of every tree stays out of the envelope, 4.50 m above carriageways and 2.50 m above pavements, yards and trails. A tree whose crown enters the envelope is moved by at most 3 m onto free ground, or takes the narrowest model of its species; if that's not enough its scale is reduced and, as a last resort, the tree is removed. Every plant rests on the ground under its trunk (terrain or backfill behind walls) and no trunk stands inside walls, buildings, parapets or fences. The step works on the level as already written, both in the build and on the published level, and `check_level.py` measures the same rules.
- **Road markings on the whole network** (`network_markings.py`, `ortho10.py`, `markings_net.py`): centre, lane and edge lines, dashed or solid, detected in the 10 cm orthophoto along every road, plus yellow pedestrian crossings, stop lines, arrows and hatched areas. In stretches covered by trees or in shadow a line seen on both sides continues for up to 60 m; longer stretches stay unpainted. Yellow (faded too) is calibrated on the pedestrian crossings recorded in OpenStreetMap and only goes on grey asphalt; wide blobs with a vehicle's windows and shadow and reflections on dark cars are discarded. The result is in `dati/network_markings.json.gz`. The Magliaso–Pura cantonal road keeps its markings verified in the photos.
- **AI traffic**: one-way streets from OpenStreetMap; roundabouts (anticlockwise) and dual carriageways (keep right) from swissTLM3D; roads with a general traffic ban have drivability 0.1.
- **Pinned OpenStreetMap data** in `dati/osm_area.json.gz` and `dati/osm_communes.json.gz` (Overpass extract of 28.9.2026, completed on 30.9.2026 with the strips of the v2.2 corridors, © OpenStreetMap contributors, ODbL 1.0 licence): the release uses these, so it doesn't change with OSM and doesn't depend on the Overpass servers; `download_osm.py --pin` updates them.
- **Signs and street furniture from OpenStreetMap** (`props_osm.py`): STOP and give-way where OSM records them, with the panel drawn (not photographed), on the right-hand edge of the road they belong to; benches, bins and street lamps with the models already used by the level.
- **Railway** (`railway.py`): the FLP (metre gauge) and SBB tracks from swissTLM3D, with sleepers, rails, ballast, level crossings flush with the road and bridges. The tracks sit at the real swissTLM3D height: where the level's terrain is higher a cutting is dug (along the lake in Agno, under the embankment of the cantonal road), where it is lower the track sits on a ballast embankment; those under the car park of Ponte Tresa station are not built, like the tunnels. The overhead line is not built.
- **The Tresa at Ponte Tresa** (`water.py`): the lake model's dam is at the weir, 420 m downstream, and no longer at the outlet. The stretch at lake level, under the border bridge, has water.
- **Zones, roads and log** (`zone_report.py`): `verifica/ZONE.md` (status by municipality), `verifica/STRADE.md` (every road of the network with the status of each aspect) and `verifica/REGISTRO.md` (differences found, action, status).

### Version 2.0: area, road network, bridges

- **Area** (`area.py`, `config.BOUNDARY`): the union of three parts; the terrain is a block of 8192 × 8192 samples at 1.5 m (12.3 km per side).
  - The quadrilateral of the four given points, widened by 150 m.
  - The corridor of the Magliaso–Pura cantonal road.
  - The Magliaso–Agno–Bioggio–Manno–Gravesano cantonal road, with 150 m around it and the whole strip between the road and the east side of the quadrilateral. `strade_extra.py` extracts it from swissTLM3D (shortest path over the Canton's roads) and saves it in `dati/cantonale_gravesano.json`: this way the area doesn't depend on swissTLM3D, which is downloaded based on the area.
  - (v2.2) A 100 m corridor around the roads that left the map: the pass above Gravesano to Arosio (Stradón da Rós, the «Penudria»), the Ponte Tresa–Caslano–Magliaso cantonal road and, in Caslano, the village from the station to the lake and Via Torrazza up to the Torrazza. `strade_extra.py` computes them like the Gravesano cantonal road and saves them in `dati/strade_extra_v22.json`; a pocket that a corridor closes off against the rest of the area is included.
- **Network** (`network.py`): all swissTLM3D lines in the area, i.e. roads, forest roads, trails, mule tracks, stairways and bridges; tunnels are excluded. The lines are split at junctions, re-centred on the carriageways of the official survey and sampled every 2 m.
- **Profile** (`network_surface.py`): a single least-squares system over all the stations of the network.
  - Fit to the DTM, smoothness by road class, a single height at junctions, Tukey weights against survey anomalies.
  - The cantonal road is constrained to the v1.1 surface.
  - On bridges the profile between the abutments counts, except on culverts, where swissTLM3D and the DTM lie on the ground.
- **Surfaces** (`network_mesh.py`): the polygons of the official survey (carriageways, pavements, yards) and a strip along the lines with no survey polygon.
  - Heights come from projecting onto the lines within 6 m of the carriageway; yards far from the lines follow the DTM.
  - No surface goes more than 0.75 m below the lowest bare ground within 1 m.
  - The terrain is carved under the built meshes (`road_mesh.carve_window`): every vertex whose triangles touch a mesh drops 10 cm below the lowest face in the square of one grid step around it, so the terrain doesn't stick out even between one vertex and the next.
- **Walls** (`walls.py`): every terrain vertex whose triangles touch a wall drops to the base of the wall, so the 1.5 m grid doesn't make the terrain stick out in front of the face. Behind retaining walls a mesh on the terrain grid (`build_backfill`) puts the ground back at its level, in the material of the surrounding terrain. A survey wall that sticks out more than 30 cm above a carriageway, or above the passage strip around a line, is cut there (`drive_free`, `above_way`): the survey and swissTLM3D don't always agree, and a wall drawn across a road would block it.
- **Buildings** (`buildings_mesh.py`): where a building stands on a road or trail of the network (underpasses, the canopy of the Ponte Tresa customs post, an alley under a bell tower, a swissTLM3D line drawn inside a house) a passage 4.2 m high on roads and 3 m on trails is cut, closed by a ceiling and walls (`passages`); under a lower roof the passage stops under the roof, if at least 3 m (2.2 m on trails) remain.
- **Bridges** (`bridges.py`): deck, parapets, piers (never on a road or trail), terrain lowered under the slab. The manual corrections are in `dati/ponti.json` (`z0`, `z1`, `profile` `straight` or `tlm`, `type`, `skip`); `tlm` follows the swissTLM3D 3D line, for footbridges with stairs over a road. The check sheets are made with `bridge_report.py`.
- **Verification** (`check_level.py`, `review_map.py`, `render3d.py`):
  - automatic checks over the whole map, with the locations of the problems; among them the obstacles on the carriageway, searched along every road and trail at 0.5 and 1.6 m height against all solid meshes, and holes in the terrain;
  - 3D screenshots of the level without the game (three.js in Chromium), with an overview from above, bridges, roads, trails, villages and flagged spots.

## Sources and licences

The project's own work is under CC BY-NC 4.0, free for non-commercial use; commercial use needs permission and a paid licence (info@wintrymichi.ch). See [`LICENSE`](../LICENSE). The sources below keep their own licences.


- © swisstopo: swissALTI3D, SWISSIMAGE 10 cm, swissBUILDINGS3D 3.0, swissSURFACE3D (open geodata of the Swiss Confederation).
- Official survey: Ufficio del catasto e dei riordini fondiari (Cadastre and Land Consolidation Office), Canton Ticino (via geodienste.ch).
- © swisstopo: swissTLM3D (road and trail network, bridges), swissNAMES3D (villages), SWISSIMAGE 2 m (v2.0).
- © OpenStreetMap contributors (ODbL): minor roads for the AI network in the 1.x versions (since v2.0 the AI network comes from swissTLM3D).
- Copernicus DEM GLO-30 (© DLR e.V. / Airbus, provided under COPERNICUS by the EU and ESA): distant background.
- Federal Register of Buildings and Dwellings (RBD/GWR, Federal Statistical Office): category, period and floors of the buildings (v2.2).
- © OpenStreetMap contributors (ODbL): one-way streets, signs, stops, street furniture and, since v2.2, shops and businesses (`dati/osm_pois.json.gz`).
- Street-level photos (Mapillary, Panoramax, KartaView and my own photos): visual reference only, for poses, objects, colours, guardrails, materials and verification. The repository and the release contain no street photos; since v2.2 the photographic textures are not used even in local builds (except with `MAGLIASO_NO_PHOTO_TEXTURES=0`, for private study).
