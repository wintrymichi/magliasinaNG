# Repository layout

Part of the [README](../README.md).

Every file of the repository and what it is; the folders of screenshots and renders are one line each (the check folders of `beamng/verifica/v2.8/` also hold a `render3d/` folder with the before/after renders). The folders marked *local only* are not in the repository. The scripts are described in more detail in [`beamng/README.md`](../beamng/README.md) (*Script order* and the technical notes by version), the pinned data in [`beamng/dati/`](../beamng/dati) and the checks in [`beamng/verifica/`](../beamng/verifica).

```
.
├── README.md                                 # The main page for players: install, requirements, where to drive, problems
├── CHANGELOG.md                              # What changed in each version of the map, newest first
├── docs/release/RELEASE_v*.md                # Release notes, one per version (v2.0 … v3.4)
├── docs/discord/v*.md                       # Discord announcements, one per version (Italian, how to: README.md)
├── docs/gallery.md                           # Pictures of every version, with how each was tested
├── docs/how_the_map_is_made.md               # The pipeline in short, how a release is built, the panorama dataset
├── docs/quality_and_verification.md          # Automatic checks, drive test, photo review, in-game tests
├── docs/sources_and_licences.md              # Licence, data sources and attribution, credits
├── docs/repository_layout.md                 # This file
├── docs/problemi_noti.md                     # Known problems of the map, for the Claude sessions (place, coordinates, state)
├── docs/lezioni/*.md                         # Lessons of earlier Claude sessions, one file per topic
├── docs/studi/                               # Studies and plans copied from the project docs, with an index (README.md)
├── docs/tests.md                             # How to run the fast pytest suite of the pipeline
├── docs/tools/                               # Scripts that check the docs (links, the CLAUDE.md split)
├── .gitignore                                # Keeps the local street photos and Python caches out
├── panorami/                                 # 360° panoramas (local only, not in the repository)
├── viste/                                    # 16 perspective views per panorama (local only)
├── storici_2013_2014/                        # Panoramas of 2013/2014 (local only)
├── .github/                                  # GitHub configuration
│   └── workflows/                            # GitHub Actions (status and proposals: docs/manutenzione.md)
│       ├── classifiche_deploy.yml            # Deploys the time trial leaderboard worker
│       ├── launcher.yml                      # Builds and tests the Windows launcher
│       ├── nightly_build.yml                 # Nightly build from scratch to the pre-release "nightly" (v3.0.40)
│       ├── nightly_patch.yml                 # Patches the nightly zip in place with a finishing step
│       ├── prestazioni_deploy.yml            # Tests and deploys the performance data worker
│       ├── pages.yml                         # Uploads web/ to the website when web/ changes on main
│       ├── release.yml                       # Publishes a release from beamng/release/<version>.json
│       ├── release_notes.yml                 # Updates the notes of a published release from docs/release/RELEASE_<tag>.md
│       ├── discord_changelog.yml             # Posts the short changelog of a new version on Discord
│       ├── street_reference.yml              # Open street photos: download, fit, segment, small results (v3.0.40)
│       ├── tests.yml                         # Fast pytest suite and ruff check of the pipeline
│       └── v3_build_test.yml                 # Test build from scratch, checks and the zip to test (v3.0)
├── beamng/                                   # The BeamNG.drive map
│   ├── README.md                             # Pipeline guide: building, script order, notes by version
│   ├── pipeline/                             # Python pipeline: from open data to the level zip
│   │   ├── README_livello.md                 # Player README copied into the level as README.md
│   │   ├── ai_roads.py                       # Invisible AI DecalRoads that BeamNG builds its navgraph from
│   │   ├── ambient_sounds.py                 # Water sounds of the game by the rivers, streams and lake (v3.0.40)
│   │   ├── area.py                           # Playable area polygon: boundary plus road corridors
│   │   ├── asset_bounds.py                   # Bounding boxes of vanilla DAE shapes read from game zips
│   │   ├── backdrop.py                       # Distant terrain ring mesh around the block, visual only
│   │   ├── bld_textures.py                   # Procedural building textures and the openings atlas
│   │   ├── bng.py                            # Level writers: .ter terrain, scene NDJSON, materials, DAE
│   │   ├── bridge_report.py                  # Bridge review sheets: profile and three views per bridge
│   │   ├── bridges.py                        # Bridge decks, parapets and piers on swissTLM3D bridge lines
│   │   ├── build_level.py                    # Assembles the level and runs its finishing steps (FINISH)
│   │   ├── build_rasters.py                  # Resamples swisstopo DTM, DSM and orthophoto to map grids
│   │   ├── buildings_mesh.py                 # Building meshes from swissBUILDINGS3D LOD2 in 256 m tiles
│   │   ├── calib_camheight.py                # Panorama camera height calibration (camera_height.json)
│   │   ├── calibrate_attitude.py             # Sign convention of panorama pitch/roll from verticals
│   │   ├── camera.py                         # Equirectangular panorama camera model and rotations
│   │   ├── canopy.py                         # Moves trees out of road clearance and solids, onto ground
│   │   ├── carryover.py                      # Route paint and props carried over from the released level
│   │   ├── catenary_tour.py                  # Before/after views of the railway overhead line check (v2.8)
│   │   ├── check_level.py                    # Pre-release checks of roads, obstacles, trees, AI and files
│   │   ├── clearance.py                      # Keeps vegetation off paved surfaces, AI lines on one surface
│   │   ├── config.py                         # Shared paths, LV95-to-local coordinates and map extent
│   │   ├── copy_materials.py                 # Copies vanilla material definitions into the level
│   │   ├── direction_signs.py                # Direction signs at the roundabout exits (v3.0) and junctions (v3.0.40)
│   │   ├── doubles.py                        # What the level has twice: signs, guard rails, walls (v2.8)
│   │   ├── download_av.py                    # Downloads Ticino cadastral survey layers (MOpublic WFS)
│   │   ├── download_gwr.py                   # Downloads the Federal Register of Buildings extract (GWR)
│   │   ├── download_osm.py                   # OSM extract (Overpass): roads, signs, POIs, communes (v2.1)
│   │   ├── download_swisstopo.py             # Downloader of swisstopo DTM, DSM, orthophoto, 3D buildings
│   │   ├── download_tlm.py                   # Streamed swissTLM3D extract: roads, railway, streams (v2.0)
│   │   ├── download_worldcover.py            # ESA WorldCover 2021 land cover around the map (v3.0)
│   │   ├── drive_context.py                  # Drive-test events by site: junction, seam, bridge end (v2.2)
│   │   ├── drive_test.py                     # Virtual quarter-car drive test of every road and path (v2.2)
│   │   ├── extract_buildings.py              # Extractor of swissBUILDINGS3D LOD2 walls, roofs and floors
│   │   ├── facades.py                        # Facades: windows, doors, shops, balconies, roofs (v2.2)
│   │   ├── far_trees.py                      # Far trees away from roads: drawn models, imposters (v2.7, baked since v3.0.40)
│   │   ├── fences.py                         # Railings and fences on roadside wall crests, from panoramas
│   │   ├── final_screenshots.py              # Final in-game check views: signs, markings, tracks (v2.7)
│   │   ├── fix_probe.py                      # Why a road has a step: cells and top faces around it (v3.0)
│   │   ├── forest_fill.py                    # Far trees on the woods outside the cadastral survey (v3.0)
│   │   ├── bus_shelters.py                   # Shelters with a bench at the bus stops (v3.0)
│   │   ├── fuel_stations.py                  # Petrol stations: canopies, pump islands, price totems, refuelling (v3.0)
│   │   ├── game_paths.py                     # The game's own files where BeamNG.drive 0.40 keeps them (v3.0.40)
│   │   ├── geo.py                            # Raster helpers: LV95 tile mosaics and the local Grid class
│   │   ├── groundcover.py                    # GroundCover grass and flowers (v2.6) and shrubs (v2.8)
│   │   ├── guardrail_mesh.py                 # Guard rails from the game's Italy models along the runs (v2.8)
│   │   ├── guardrails.py                     # Cantonal road guardrails from LiDAR, checked in panoramas
│   │   ├── guardrails2.py                    # Cantonal road guardrails by multi-view panorama voting
│   │   ├── house_extras.py                   # Flower boxes and woodpiles at the houses (v3.0)
│   │   ├── houses_tour.py                    # House details check: sites, renders, game views (v2.8)
│   │   ├── ingame_screenshots.py             # In-game camera tour for the README screenshots (v2.6)
│   │   ├── islands.py                        # Raised traffic islands with the keep-right sign (v3.0)
│   │   ├── italy_mats.py                     # Materials on the textures of the game's Italy level (v3.0)
│   │   ├── lake_tour.py                      # Piers and boats check: sites, renders, game views (v2.8)
│   │   ├── lamps.py                          # Street lamps: cantonal road (panoramas), villages (v2.8)
│   │   ├── lamps_tour.py                     # Village street lamps check: sites, renders, views (v2.8)
│   │   ├── landmark_textures.py              # Textures of the bell chambers, portals, windows and granite (v3.0.40)
│   │   ├── landmarks.py                      # Churches, bell towers and the Monte Lema cable car (v3.0.40)
│   │   ├── landmarks_pack.py                 # Development pack of the landmark sites (v3.0.40)
│   │   ├── landmarks_preview.py              # Before/after renders of the landmark sites (v3.0.40)
│   │   ├── landcover.py                      # Cadastral survey land cover: 0.5 m raster and local polygons
│   │   ├── lidar_extract.py                  # Non-vegetation LiDAR points near the cantonal road and walls
│   │   ├── marking_votes.py                  # Panorama votes on cantonal road marking cells and polygons
│   │   ├── markings.py                       # Cantonal road lines traced in the straightened orthophoto
│   │   ├── markings_clean.py                 # Network paint redrawn as Swiss road markings (v2.7)
│   │   ├── markings_decals.py                # Cantonal road markings as painted mesh strips
│   │   ├── markings_net.py                   # Network road paint as meshes on the road faces (v2.1)
│   │   ├── markings_photo.py                 # Cantonal road edge lines by multi-view panorama voting
│   │   ├── markings_raster.py                # Cantonal road crossings, stop lines, arrows from 10 cm ortho
│   │   ├── markings_rules.py                 # Road markings of the whole network by the Swiss rules (v3.0)
│   │   ├── markings_state.py                 # Marking state in the 2022 panoramas: unmarked, red bands
│   │   ├── markings_std.py                   # Road paint from a library of standard pieces (v2.8)
│   │   ├── mesh_strips.py                    # Simplifies steep road mesh strips within 4 mm (v2.5)
│   │   ├── missing_buildings.py              # Missing and gone buildings vs swissBUILDINGS3D (v2.2)
│   │   ├── missing_veg.py                    # Shrubs seen in the panoramas but missing in the game
│   │   ├── network.py                        # Road and path network from swissTLM3D, in stations (v2.0)
│   │   ├── network_markings.py               # Road paint of the whole network from the 10 cm ortho (v2.1)
│   │   ├── network_mesh.py                   # Drivable meshes of the whole road and path network (v2.0)
│   │   ├── network_surface.py                # Smooth heights, grade and cross slope per station (v2.0)
│   │   ├── objects.py                        # Benches, bins, hydrants, mailboxes located from street photos
│   │   ├── ogr_tin.py                        # Reads swissBUILDINGS3D TIN layers via GDAL ctypes (v2.0)
│   │   ├── optimize_level.py                 # Lighter level: merged tiles, welded meshes, culling (v2.5)
│   │   ├── ortho.py                          # On-demand reader of the local 10 cm SWISSIMAGE tiles
│   │   ├── ortho10.py                        # Window reads of the 10 cm SWISSIMAGE cloud GeoTIFFs (v2.1)
│   │   ├── osm.py                            # OpenStreetMap data of the area in local coordinates (v2.1)
│   │   ├── osm_surface.py                    # Road and path surface categories from OSM tags (v2.4)
│   │   ├── paesi_interi.py                   # The whole villages of Caslano and Arosio for the area (v3.0.40)
│   │   ├── package.py                        # Zips the built level as a BeamNG mod into dist/, its digest
│   │   ├── palms.py                          # Windmill palms in lakeside gardens, model drawn here (v2.4)
│   │   ├── pano_strip.py                     # Straightened road strip coloured from street panoramas
│   │   ├── patch_far_imposters.py            # Patch: the baked far tree imposters into a built zip (v3.0.40)
│   │   ├── patch_release.py                  # Patch: the v1.1 road fixes into the v1.0 zip (v1.1)
│   │   ├── paved_tour.py                     # Sites and before/after views of the paved edges check (v2.8)
│   │   ├── photo_votes.py                    # Multi-view label votes of segmented panoramas at 3D points
│   │   ├── places.py                         # Villages from swissNAMES3D for the spawn points (v2.0)
│   │   ├── poles.py                          # Poles, lamps and sign plates located in segmented panoramas
│   │   ├── prepare_work.py                   # Seeds WORK with the photo results kept in dati (v2.0)
│   │   ├── preview_smooth.py                 # Quick 3D preview of the smoothed survey curves (v3.0)
│   │   ├── props.py                          # Lamps, poles, sign plates and furniture from the photos
│   │   ├── props_osm.py                      # STOP signs, benches, lamps and bus stops from OSM (v2.1)
│   │   ├── qa_log.py                         # Writes the visual review log dati/qa_review.json (v2.2)
│   │   ├── races.py                          # Time trials over the AI roads as missions of the game (v3.0.40)
│   │   ├── railway.py                        # Railway tracks, ballast and bridges from swissTLM3D (v2.1)
│   │   ├── refine_poses.py                   # Panorama poses refined against orthophoto and DTM
│   │   ├── render3d.py                       # Headless three.js screenshots of a built level for review (v3.0: game textures and models)
│   │   ├── render3d_models.py                # Stand-ins for the game's models in render3d.py (v3.0)
│   │   ├── render3d_textures.py              # Stand-ins for the game's textures in render3d.py (v3.0)
│   │   ├── review_map.py                     # Review screenshots of the whole map with render3d (v2.0)
│   │   ├── review_report.py                  # Writes REVISIONE.md: road-by-road street photo review (v2.2)
│   │   ├── rivers.py                         # Water meshes and material of the surveyed rivers (v2.4)
│   │   ├── road_mesh.py                      # Road surface meshes from the cadastral paved polygons
│   │   ├── road_profile.py                   # Carriageway edges and width along the cantonal road
│   │   ├── road_strip.py                     # Straightened orthophoto strip of the cantonal road
│   │   ├── parking.py                        # Parking spots for the parked cars and white bays (v3.0)
│   │   ├── road_wear.py                      # Tyre tracks, patches and dusty edges on the asphalt (v3.0)
│   │   ├── roadheight.py                     # Fitted heights of the paved surfaces (road_surface.npz)
│   │   ├── roadside_tour.py                  # Sites and before/after views of the roadside check (v2.8)
│   │   ├── roadside_walls.py                 # Retaining walls along the cantonal road from DTM and photos
│   │   ├── run_catenary_screenshots.ps1      # In-game screenshots and fps of the catenary check (v2.8)
│   │   ├── run_final_screenshots.ps1         # Final in-game test of the zip: shots, load time, fps (v2.7)
│   │   ├── run_houses_screenshots.ps1        # In-game before/after check of the house details (v2.8)
│   │   ├── run_lake_screenshots.ps1          # In-game before/after check of lake piers and boats (v2.8)
│   │   ├── run_lamps_screenshots.ps1         # In-game day/night check of the street lamps (v2.8)
│   │   ├── run_paved_screenshots.ps1         # In-game before/after check of the flush paved edges (v2.8)
│   │   ├── run_readme_screenshots.ps1        # In-game README screenshots via magliaso_readme (v2.6)
│   │   ├── run_roadside_screenshots.ps1      # In-game check of delineators and wooden pole lines (v2.8)
│   │   ├── run_signs_more_screenshots.ps1    # In-game check of the unmapped warning/parking signs (v2.8)
│   │   ├── run_signs_screenshots.ps1         # In-game road-sign screenshots via magliaso_signs (v2.7)
│   │   ├── run_understory_screenshots.ps1    # In-game check of undergrowth and darker forest floor (v2.8)
│   │   ├── run_unpaved_screenshots.ps1       # In-game before/after check of the unpaved tracks (v2.7)
│   │   ├── run_v28_screenshots.ps1           # Full in-game release test: 9 checks, fps, memory (v2.8)
│   │   ├── run_validation.ps1                # In-game camera tour at the panorama poses (v1.0)
│   │   ├── run_wall_fill_screenshots.ps1     # In-game before/after check of the ground behind walls (v2.8)
│   │   ├── same_textures.py                  # One file for each identical texture of the level (v3.0.40)
│   │   ├── screenshots.py                    # README views rendered with render3d.py, no game (v2.2)
│   │   ├── segment_views.py                  # Mask2Former segmentation of the panorama views (v1.0)
│   │   ├── shopfronts.py                     # Shop fronts: signs, awnings and what stands outside (v3.0)
│   │   ├── signs_ch.py                       # Swiss road sign plates (OSStr) drawn as textures (v2.7)
│   │   ├── signs_more.py                     # Placement rules for unmapped warning/parking signs (v2.8)
│   │   ├── signs_more_tour.py                # Sites, renders and game views of the unmapped signs (v2.8)
│   │   ├── signs_net.py                      # Road sign positions from OSM tags and Swiss rules (v2.7)
│   │   ├── signs_screenshots.py              # Camera tour of the in-game road-sign check (v2.7)
│   │   ├── smooth_geom.py                    # Curves of the cadastral survey smoothed (v3.0)
│   │   ├── solve_poses.py                    # Viterbi solve of panorama poses on the orthophoto (v1.0)
│   │   ├── steep_skin.py                     # Steep banks along the roads as a smooth skin (v3.0)
│   │   ├── strade_extra.py                   # Gravesano, Arosio, Caslano roads via swissTLM3D (v2.0, v2.2)
│   │   ├── street_life.py                    # Bins, hydrants, terraces, mirrors and props by rules (v3.0)
│   │   ├── street_*.py                       # Open street photo reference: fit, segment, hedges, fountains (v3.0.40)
│   │   ├── surface_fit.py                    # Thin-plate fit of the paved surfaces to the DTM (v1.1)
│   │   ├── surface_textures.py               # Procedural gravel, earth and stone road textures (v2.4)
│   │   ├── sv_facades.py                     # Facade and shutter colours measured in street photos (v2.2)
│   │   ├── sv_guardrails.py                  # Guard rails of the whole network seen in street photos (v2.2)
│   │   ├── sv_review.py                      # Contact sheets: orthophoto, street photos, map render (v2.2)
│   │   ├── sv_segment.py                     # Mask2Former segmentation of street panoramas (v2.2)
│   │   ├── sv_walls.py                       # Survey wall materials classified from street photos (v2.2)
│   │   ├── terrain.py                        # BeamNG terrain builder: heights and material layers
│   │   ├── terrain_colors.py                 # Terrain material colours measured in orthophoto and photos
│   │   ├── test_load.ps1                     # Load test in BeamNG: screenshot and beamng.log errors
│   │   ├── texture_buildings.py              # Facade photo textures near the Cantonale (local build only)
│   │   ├── texture_walls.py                  # Wall photo textures near the Cantonale (local build only)
│   │   ├── texturing.py                      # Projective texturing of walls/facades and atlas packing
│   │   ├── traffic_probe.py                  # AI network of v3.0.40 on the released level, without a build (v3.0.40)
│   │   ├── traffic_report.py                 # Numbers of the in-game traffic test: AI graph, stuck cars (v3.0.40)
│   │   ├── trees.py                          # Tree tops and crowns from the canopy height model
│   │   ├── understory.py                     # Shrubs and hedges from the 0.6-6 m vegetation height
│   │   ├── understory_tour.py                # Sites, renders and views of the undergrowth check (v2.8)
│   │   ├── unpaved_tour.py                   # Sites, views and drives of the unpaved tracks check (v2.7)
│   │   ├── v28_check.py                      # Check of the chained v2.8 patches against each alone (v2.8)
│   │   ├── v28_tour.py                       # In-game tour of the views of all nine v2.8 checks (v2.8)
│   │   ├── validate_metrics.py               # Photo vs game segmentation agreement, IoU per class group
│   │   ├── validation.py                     # Validation camera tour and photo crops at the panorama poses
│   │   ├── vanilla.py                        # Game-derived files taken from the released level zip (v2.0)
│   │   ├── vegetation.py                     # Forest items for the measured trees: model choice and scale
│   │   ├── verify_report.py                  # VERIFICA.md summary and chart of the full validation
│   │   ├── vine_textures.py                  # Drawn textures of the vine rows (v3.0)
│   │   ├── vineyards.py                      # Vine rows in the survey's vineyards (v2.4; v3.0 vines on their wires)
│   │   ├── wall_caps.py                      # Wall tops near the road capped where photos see no wall
│   │   ├── wall_fill_tour.py                 # Sites, renders and views of the wall backfill check (v2.8)
│   │   ├── walls.py                          # Cadastral walls: meshes, terrain carving beside them
│   │   ├── water.py                          # Lake Lugano as water blocks that stop at its shore (v2.0)
│   │   ├── zone_report.py                    # Zones, road checklist and discrepancy register (v2.1)
│   │   └── bng_lua/                          # Game extensions for the in-game tours
│   │       ├── magliaso_readme.lua           # In-game README screenshots from the free camera (v2.6)
│   │       ├── magliaso_signs.lua            # In-game road-sign screenshot tour with fps log (v2.7)
│   │       ├── magliaso_traffic.lua          # In-game traffic test: the AI graph and how the traffic drives (v3.0.40)
│   │       ├── magliaso_unpaved.lua          # In-game unpaved track check: views, drive probe, fps (v2.7)
│   │       └── magliaso_validate.lua         # In-game validation screenshots at the panorama poses
│   ├── beammp/server/                        # Self-updating tools for the public BeamMP server (map zips, BeamMP-Server)
│   ├── dati/                                 # Small results pinned for the release builds
│   │   ├── asset_bounds.json                 # Tree model sizes at scale 1, for builds without the game
│   │   ├── attitude_convention.json          # Sign convention of the panorama pitch and roll
│   │   ├── buildings_diff.json               # Added and demolished buildings with their evidence (v2.2)
│   │   ├── camera_height.json                # Calibrated panorama camera height above the road
│   │   ├── camera_height_calib.json          # Ground-registration score per panorama and camera height
│   │   ├── cantonale_route.json              # Positions and angles of the 366 Magliaso–Pura route panoramas
│   │   ├── cantonale_gravesano.json          # Magliaso–Gravesano cantonal road line in LV95 (v2.0)
│   │   ├── facade_colors.json                # Plaster and shutter colours per building, from photos (v2.2)
│   │   ├── far_imposters/                    # Far tree imposters baked by BeamNG 0.40, md5 of their models (v3.0.40)
│   │   ├── fences.json                       # Railings and fences on Magliaso–Pura walls, from panoramas
│   │   ├── guardrails_final.json             # Magliaso–Pura guardrails from photo votes and LiDAR
│   │   ├── guardrails_sv.json                # Guardrails of the whole network seen in street photos (v2.2)
│   │   ├── gwr_area.json.gz                  # Pinned Federal Register of Buildings (GWR) extract (v2.2)
│   │   ├── lamps.json                        # Magliaso–Pura street lamps triangulated in the panoramas
│   │   ├── marking_poly_votes.json           # Photo votes per orthophoto marking polygon of the route
│   │   ├── marking_votes.npz                 # Lane-marking photo votes on the route's road strip grid
│   │   ├── markings.json                     # Magliaso–Pura centre and edge lines from the orthophoto
│   │   ├── markings_photo.json               # Magliaso–Pura edge lines voted in the panoramas
│   │   ├── markings_raster.json              # Route's crossings, stop lines and arrows from the orthophoto
│   │   ├── markings_state.json               # Road markings as of Oct 2022: unmarked spans, red bands
│   │   ├── network_markings.json.gz          # Road paint of the whole network from the orthophoto (v2.1)
│   │   ├── objects.json                      # Street furniture (benches, bins, hydrants) from panoramas
│   │   ├── osm_area.json.gz                  # Pinned OpenStreetMap extract of the area (v2.1)
│   │   ├── osm_communes.json.gz              # Pinned OSM municipality boundaries of the area (v2.1)
│   │   ├── osm_pois.json.gz                  # Pinned OSM shops, bars and offices for shop fronts (v2.2)
│   │   ├── photo_shrubs.npz                  # Shrubs seen in the photos but missing in the game
│   │   ├── poles.json                        # Poles, utility poles and sign plates from the panoramas
│   │   ├── ponti.json                        # Bridge list with the manual deck corrections (v2.0)
│   │   ├── poses.json                        # Calibrated poses of the 366 street panoramas
│   │   ├── qa_review.json                    # Log of the photo/map review: findings and actions (v2.2)
│   │   ├── road_profile.npz                  # Magliaso–Pura carriageway centre, edges and width
│   │   ├── roadside_walls.json               # Retaining walls along the route missing from the survey
│   │   ├── signs_panorama.json               # Codes of the cantonal road's panorama sign plates (v2.7)
│   │   ├── strade_extra_v22.json             # Roads to Arosio, Caslano and the Torrazza in LV95 (v2.2)
│   │   ├── terrain_colors.json               # Measured base colours of the terrain materials
│   │   ├── trees.npz                         # Trees of the 4 × 4 km corridor from the canopy model (v1.0)
│   │   ├── understory.npz                    # Shrubs and hedges along the route from the canopy model
│   │   ├── vineyard_rows.json                # Vine row directions measured on the orthophoto (v2.4)
│   │   ├── wall_caps.json                    # Photo-checked crest heights of the walls near the route
│   │   └── wall_materials.json               # Wall materials (stone, concrete, plaster) from photos (v2.2)
│   └── verifica/                             # Checks, reviews, screenshots and renders
│       ├── canopy_v2.0.json                  # Vegetation checks of the v2.0 level, baseline (v2.1)
│       ├── check_level.json                  # Automatic level checks: problem counts and places (v2.4)
│       ├── concordanza_percorso.png          # Plot of photo/game agreement along the cantonal road (v1.0)
│       ├── drive_test.json                   # Virtual drive test: events per road class and place (v2.4)
│       ├── drive_test_v2.1.json              # Virtual drive test of the v2.1 level, baseline (v2.2)
│       ├── metrics_final.json                # Per-view segmentation metrics of VERIFICA.md (v1.0)
│       ├── metrics_full1.json                # Per-view metrics before the last correction round (v1.0)
│       ├── REGISTRO.md                       # Log of map/reality differences, action, status (v2.1, v2.2)
│       ├── revisione.json                    # Per-road street photo review data for REVISIONE.md (v2.2)
│       ├── REVISIONE.md                      # Road-by-road review against the street photos (v2.2)
│       ├── signs_v2.7.json                   # Every road sign placed: position, facing, plates (v2.7)
│       ├── signs_v2.7.png                    # Contact sheet of the Swiss sign plates drawn (v2.7)
│       ├── STRADE.md                         # Every road of the network with each check's status (v2.1)
│       ├── VERIFICA.md                       # Photo vs game segmentation agreement, 1464 views (v1.0)
│       ├── ZONE.md                           # Per-municipality figures and check status (v2.1)
│       ├── zone_report.json                  # Data of ZONE.md and STRADE.md, per zone and road (v2.1)
│       ├── mappa/                            # Render sheets: roads, trails, villages, flagged spots (v2.0)
│       ├── ponti/                            # Table and profile sheets of every bridge (v2.0)
│       ├── screenshots/                      # In-game README views (v2.6), v2.7 checks and v2.8 driver/chase/aerial shots
│       │   ├── signs_v2.7/                   # In-game shots of each sign kind, near and far (v2.7)
│       │   └── v2.7/                         # In-game test of the final zip: views, load time, fps (v2.7)
│       ├── v2.1/                             # Renders of markings, STOP, railway, Tresa bridge (v2.1)
│       ├── v2.3/                             # Before/after renders: Magliaso road, thinned woods (v2.3)
│       ├── v2.4/                             # Before/after renders: road surfaces, houses, river (v2.4)
│       ├── v2.7/                             # Marking renders, unpaved-track checks, game test plan (v2.7)
│       │   └── unpaved/                      # Before/after in-game shots and drives, unpaved tracks (v2.7)
│       └── v2.8/                             # Checks of the nine patches and of the chained build (v2.8)
│           ├── final_test_plan.md            # In-game test plan of the whole zip before release (v2.8)
│           ├── build/                        # Chained-build check: digest, object feet, clearances (v2.8)
│           ├── catenary/                     # Report, before/after renders: railway overhead line (v2.8)
│           ├── houses/                       # Report, before/after renders: gutters, aerials, PV (v2.8)
│           ├── lake/                         # Report, before/after renders: lake piers and boats (v2.8)
│           ├── lamps/                        # Report, before/after renders: village street lamps (v2.8)
│           ├── paved_edges/                  # Report, before/after renders: paved edges made flush (v2.8)
│           ├── roadside/                     # Report, map, before/after renders: delineators, poles (v2.8)
│           ├── signs/                        # Report, before/after renders: warning, parking signs (v2.8)
│           ├── understory/                   # Report, before/after renders: darker forest floor (v2.8)
│           └── wall_fill/                    # Report, before/after renders: backfill behind walls (v2.8)
└── web/                                      # Project website (GitHub Pages)
    ├── README.md                             # Website files, publishing and DNS setup
    ├── CNAME                                 # Custom domain of the website on GitHub Pages
    ├── index.html                            # The website's single page: map, drives, pictures, download
    ├── map.svg                               # Map of the playable area, roads and spawn villages
    ├── style.css                             # Website styles: map-paper colours, Swiss sign blue
    ├── img/                                  # In-game screenshots resized for the site, with thumbnails
    └── tools/                                # Scripts that draw the site's map and images
        ├── make_images.py                    # Resizes game screenshots into web/img/, full and small
        └── make_map.py                       # Draws map.svg from area.polygon() and the OSM extract
```
