# How the map is made

Part of the [README](../README.md). The scripts themselves are described in [`beamng/README.md`](../beamng/README.md).

The map is rebuilt from scratch from the data every time: there is no hand-edited level file. In short:

1. **Download the official data** for the area: terrain and surface models, aerial photos, the road network, the cadastral survey, 3D buildings, the building register, OpenStreetMap.
2. **Build the road network.** Every road and trail line is re-centred on the surveyed carriageway, and one least-squares fit computes a smooth height profile for the whole network, so heights match at every junction and gradients are the real ones.
3. **Lay the drivable surfaces** (carriageways, pavements, yards, trails) and carve the terrain 10 cm under them, so it never pokes through a road.
4. **Add everything else:** buildings with drawn façades, walls, bridges, guardrails, road markings detected in the 10 cm aerial photo, trees from the surface model, grass, rivers and the lake, the railway, signs and bus stops.
5. **Write the BeamNG level** with spawn points and the AI road network.
6. **Check it automatically** (`check_level.py`, `drive_test.py`). If the checks fail, no release is published.
7. **Finish it** (`build_level.FINISH`, since v2.8 all inside the build): make it lighter for the game (`optimize_level.py`), add the game's grass, lay the tracks and the paved edges flush, redraw the markings, bring back the far trees, put up the road signs, raise the traffic islands and the direction signs (v3.0), shade the ground behind the walls, add the undergrowth, the street lamps (lit at night), delineators and pole lines, the railway's overhead line, the piers and boats, the gutters, aerials and solar panels of the houses, and since v3.0 the wear of the asphalt, flower boxes and woodpiles, petrol stations, street life, shop fronts, the skin of the steep banks and the vineyards on the final ground, and since v3.0.40 the sounds of the water, the time trials, one file for every identical texture and the game's own files where BeamNG.drive 0.40 keeps them.

```mermaid
flowchart LR
    subgraph Sources
        A[swissALTI3D / swissSURFACE3D<br/>terrain and surface]
        B[swissTLM3D<br/>network, bridges, railway]
        C[Official survey TI<br/>carriageways, buildings, walls]
        D[swissBUILDINGS3D<br/>3D buildings]
        E[GWR building register<br/>use, period, floors]
        F[OpenStreetMap<br/>one-ways, signs, shops, surfaces]
        G[Street photos<br/>reference and measurements only]
    end
    A & B & C --> R[Network and profile<br/>network_surface.py]
    R --> M[Drivable surfaces<br/>network_mesh.py]
    D & C & E & F --> H[Buildings and façades<br/>facades.py]
    G -. colours, shutters, guardrails, walls .-> H
    M & H --> L[BeamNG level<br/>build_level.py]
    L --> O[Finishing steps<br/>build_level.FINISH:<br/>lighter level, grass, tracks, markings,<br/>far trees, signs, lamps, railway line, lake,<br/>sounds, time trials, 0.40 paths]
    O --> Q
    Q --> Z[v3.0.40 zip<br/>package.py]
```

**How a release is built.** The [`release_v2.8.yml`](https://github.com/wintrymichi/magliasinaNG/blob/e9ac2c0/.github/workflows/release_v2.8.yml) workflow builds the level from scratch on a GitHub server (*Actions* → *Release v2.8* → *Run workflow*): it downloads the data, builds the level with every finishing step, runs the checks and publishes the zip. Up to v2.8 the versions after v2.4 were patch scripts run on the previous zip; since v2.8 those steps are part of the build itself (`build_level.FINISH`), and [`v28_build_test.yml`](https://github.com/wintrymichi/magliasinaNG/blob/e9ac2c0/.github/workflows/v28_build_test.yml) makes the same zip for the test in the game. v2.8 itself is the zip of the [`final_build_test.yml`](https://github.com/wintrymichi/magliasinaNG/blob/e9ac2c0/.github/workflows/final_build_test.yml) workflow, tested in the game and published unchanged by [`release_v2.8_tested.yml`](https://github.com/wintrymichi/magliasinaNG/blob/e9ac2c0/.github/workflows/release_v2.8_tested.yml). v3.0 is built the same way by [`v3_build_test.yml`](../.github/workflows/v3_build_test.yml): the level from scratch with every finishing step, the checks and the zip to test in the game. Since v3.0.40 every build to test goes to the pre-release [*nightly*](https://github.com/wintrymichi/magliasinaNG/releases/tag/nightly), built by [`nightly_build.yml`](../.github/workflows/nightly_build.yml) when `beamng/nightly/stamp.txt` changes: it replaces the previous nightly and is never the latest release. A release is a nightly zip tested in the game. v3.1 is the exception: the nightly of 23 October 2026 (built from `21ff47b`) with nine small patches applied to its zip in place by the `nightly_patch_*` workflows of the integration branch, published before the in-game test.

```bash
cd beamng/pipeline
python build_level.py                          # the whole level, with the finishing steps
python build_level.py --finish lamps signs     # only some finishing steps, again, on the built level
python package.py magliaso_pura_v3.0.40        # the mod zip (with the time trials) and its digest
```

How to run the pipeline yourself, the environment variables, the coordinate system and the role of every script are in [`beamng/README.md`](../beamng/README.md).

**Where the numbers come from.** Coordinates are Swiss LV95 shifted to a local origin in the map (1 unit = 1 m), and heights are the real ones above sea level. The street photos never enter the map: from them the pipeline only takes numbers, like a façade colour, whether a guardrail is there, or what a wall is made of.

## The panorama dataset

The project started from a dataset of street-level panoramas along the Strada Cantonale from Magliaso to Pura (45.981686, 8.878474 → 46.001760, 8.860159, 3.7 km, almost all from October 2022). **The images are not in the repository**: the `panorami/` and `viste/` folders stay local. The repository keeps only the positions and angles the pipeline needs.

| Folder / file | Contents |
|---|---|
| `panorami/` *(local only)* | 360° equirectangular panoramas, one every ~10 m; named `NNNN_<panoId>.jpg` (NNNN = order along the road) |
| `viste/` *(local only)* | 16 perspective views per panorama (FOV 90°, 1600 × 1200): 8 directions × 2 tilts |
| `beamng/dati/cantonale_route.json` | for each panorama: lat, lon, altitude, date, camera heading, pitch and roll, distance along the road |

The views are named `NNNN_<panoId>_<direction>_p<pitch>.jpg`: the direction is relative to the direction of travel (`fwd`, `fwd_r`, `right`, `back_r`, `back`, `back_l`, `left`, `fwd_l`, in 45° steps), `p00` is the horizon and `p25` looks 25° upwards (façades, roofs, slopes).
