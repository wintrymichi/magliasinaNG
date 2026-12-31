# Street photo reference

Mapillary/Panoramax photos, pose fits, hedges, facades, roofs from photos, reference crops.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Rules and sources

- Only photos under an open licence are measured: Mapillary, Panoramax and KartaView (CC BY-SA 4.0), plus swisstopo.
  michi (2026-12-30): every number once read off other panoramas goes, everywhere, and is replaced. Gone with their
  scripts: the route's poses, house colours, guard rails, wall materials and caps, plates, lamps, poles, fences, street
  furniture, the 2022 paint, the photo shrubs. test_cantonale.py keeps their file names out of git.
- What replaced them: the axis of Magliaso - Pura from OpenStreetMap (cantonale_axis.py), its edges from the survey
  (road_profile.py), the walls beside it from the 0.5 m terrain model (roadside_walls.py), lamps, poles, plates and paint
  by the rules of the rest of the map, tones, wall materials and rails from the open photos (street_survey.py) and by a
  rule where no photo shows them.
- Before deleting data look for ALL readers, the website too: web/model/objects.bin held the lamps and terrain.bin the
  route (web/tools/make_model.py), the website's texts named the source in nine languages.
- Mapillary, swisstopo and Hugging Face are blocked from the cloud container: run the network steps in
  street_reference.yml (token from the MAPILLARY_TOKEN secret) and commit only small results. Its devpack job
  commits photos (74 MB): purge them from a branch before it is merged (rebuild the branch without them).

## Pose fits and scene

- Pose fits: a fit with a big heading turn and a mediocre building overlap was a false match (a dashcam turned 31 deg).
  Gate on IoU >= 0.45 and >= 0.6 when the heading moved more than 12 deg (street_zone.accept).
- The scene render must open the alleys (street_scene.open_alleys): the 0.5 m DSM closes narrow alleys and
  every photo there failed to fit.
- Torch with default threads in parallel zone runs oversubscribed the CPU (hours): STREET_THREADS=1 per process.

## Hedges, facades and roofs from photos

- Hedge votes landed on facades behind the strip when voted at the 3x3 max height: vote just under the cell's own
  top (street_hedges.VOTE_DOWN).
- The photo hedges were applied in understory.main(), which the build never runs: it copies dati/understory.npz
  as it is (prepare_work.py), so nightly #1 had none of them (2026-10-20). Hook new data where the build reads it
  (vegetation.py now applies understory.photo_hedges), and check the build log prints the hook's counts.
- Facade openings from Grounding DINO: about half the windows missed, eaves bands taken as balconies, a stone arcade
  as a garage. A facade with no detections must never blank a seen wall (facades.Measured.evidence); measured
  facades are off unless MAGLIASO_STREET_FACADES=1 (michi 2026-10-20).
- Roofs: the game's roofs agree with the photos within ~0.5 m (median bias +0.15 m); a one-photo difference is
  noise. Apply only with 2+ photos agreeing (street_collect ROOF_*).
- The whole-area run measured 31 roofs off by 0.5-2.9 m, 28 of them too LOW in the game, while the three test zones
  had a +0.15 m bias and nothing to move: a one-sided shift smells of a measurement bias, so they are kept in
  verifica/street/roofs_measured.json and not applied (dati/street_roofs.json empty) until sheets of them are checked.

- House tones measured nothing in three trial runs (0 facades for every house in view): in the sheets 1353-11 and 1353-13 every
  house is two records, one with walls and floors, one with the roof under another UUID, and the scene's index showed the
  roof's record. `extract_buildings.join_layers` joins them for the photo scene. The build keeps the two records (it always
  did, `buildings_mesh.canopies`). Print the counts of every test from the first trial on: two trials of 50 minutes only said "0".
- The UUIDs of swissBUILDINGS3D are not the ones of October any more (houses named in `dati/buildings_diff.json` are in the
  sheets under others). Data keyed by UUID need a position too: `street_tones.json` has "at" (`facades.tones_of`). The "gone"
  list of `buildings_diff.json` still goes by UUID alone, so it may no longer remove its 14 houses: check it.
- A trial of the survey keeps its photos and scene in the Actions cache (tiles <= 2): the next trial of the tile takes 10 minutes, not 50.

## Reference crops (luoghi_ref)

- Mapillary photos and orthophoto crops for a few points: luoghi_ref.yml commits them to beamng/verifica/luoghi/ref on
  the thread branch (a check only: never merge that folder; the photos are CC BY-SA).
- luoghi_ref read only one orthophoto tile: crops near a 1 km tile edge came out half white. It now mosaics every tile
  the crop touches.
