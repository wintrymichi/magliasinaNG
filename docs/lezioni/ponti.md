# Bridges, underpasses and railway

Bridge decks and widths, survey bridges, the Via Golf underpass, the FLP track and its bed.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Deck widths

- On a bridge the survey draws the bridge (SOSF ponte_passerella), not the carriageway (LCSF strada_sentiero), so
  network.measure_width found nothing there and the deck took the nominal width of the class (3.2 / 4.5 m, decks of
  3.8 / 5.1 m) between approaches measured at 6-9 m: about 20 of the 64 road bridges of the v3.1 test build were a
  bottleneck (2026-10-23). A deck width equal to the nominal one is the sign. Now measured in the bridge polygon, or
  as wide as the narrower approach (network.widen_bridges, one width for a bridge in pieces).
- A survey bridge polygon is not always the deck: at Ponte Tresa the Swiss half is one 19.7 x 18.6 m polygon with the
  bridgehead, and the border bridge came out 18.7 m wide (a second piece, in Italy with no survey, took it over the
  chain). Its approach was no check either (the customs square measured 15 m). Polygon widths are now capped at the
  narrower approach + 2 m (network.cap_bridge_polygons) and Ponte Tresa has "width": 11 in ponti.json (supervisor's
  review, 2026-10-23). List every widened deck with old/new and approach width before handing a width change over.

## Survey bridges

- A bridge drawn as a strip along the swissTLM3D line is only as wide as one carriageway: the Magliasina bridge is
  one 25 m deck carrying two roads, and the strip left the river showing through it for three versions. The
  survey (SOSF ponte_passerella) has the true outline, swissSURFACE3D the deck top (LiDAR class 17).
- Two swissTLM3D pieces of the SAME line (split at a node on the bridge) were paired as "twin decks" by
  twin_pairs (collinear, 0 m apart): the twin test does not tell a split line from two carriageways.
- swissALTI3D slopes down 1-3 m out from a bridge end (the bridge is removed and the abutment smeared): read the
  ground 1-3 m out (the highest) before calling an edge a drop or a join, or parapets stand across the road.
- The survey marks channelised stream banks as 'altro_rivestimento_duro' (hard surface): meshed as asphalt they
  were grey ramps into the river. landcover.channel_linings turns steep ones along a 'corso_acqua' into stones.
- A survey deck (bridges.survey_height) was eased at its edges to the bare DTM, not to the road that joins it: the
  road surfaces (corridor, network_surface) are smoothed and differ from the DTM, steps of 0.3-0.45 m at the Magliaso
  bridge corners. Join a deck to the road mesh beside it (build_level passes the road tops as `surface`).

## Testing bridges in the cloud

- The bridge thread tested in the cloud without a full build: a temporary workflow ran the downloads, network.py and
  `build_level.py roads` alone (about 35 min, the roads stage 21 min) and put the road meshes on the draft release;
  swapped into the extracted test build (roads/surfaces items + DAEs) they gave before/after renders and measures.
  First try of the road join took any road surface within 1 m: a path beside the bank pulled a deck corner 0.8 m
  down; within 0.5 m, and a surface further off is a drop (no join to the ground there either).

## Deck surfaces and ends

- Grass on the Ponte Tresa deck (v3.1 test, visual check group 6, 2026-10-25): the deck, 11 m wide since v3.1, lies on
  its Italian bank (Copernicus meadow, no survey) and paved_edges raised that ground to 5 cm under the asphalt; the
  layer stayed Grass because no_cover (no GroundCover) is made from the road carve, and the decks are not carved, only
  capped. 22 grass vertices there, 45 under all the decks. terrain.build_terrain now gives the verge twins (no cover)
  to the ground under a deck within DECK_COVER m of its slab. render3d draws no GroundCover: check grass by the layer
  under the road faces (Grass/GardenGrass vertices less than 1 m under a top face), not in a render.
- The Via Golf rail deck was a flat grey slab in the game: mp_rail_deck was a plain colour (railway.build) and its uvs
  the (x + z, y + z) of the track parts. Now Italy's m_concrete_old with box uvs, as the road decks.
- The Ponte Tresa road ends at the border on the Italian meadow (no Italian roads in the level): the deck end is flush
  with the ground (checked along the axis and 6.5 / 9 m to the sides); the "slab" of the shots is the deck's side over
  the bank. Not changed.

## Via Golf underpass

- network.SKIP left out every swissTLM3D underpass (KUNSTBAUTE Unterfuehrung) with the tunnels: Via Golf (Caslano -
  Magliaso, 874,-1306) ran down into its cutting on both sides of the FLP and ended against 4-5 m of railway embankment
  (v3.0.40, 2026-10-23). The rails there are not a TLM Bruecke: the road line carries the structure. An underpass is
  kept only under a railway and under no road (network.underpasses; Caslano station's footway runs under the Via
  Cantonale too), and the lines over it become bridges there (over_underpass). In the TLM a Treppe (stairs) is not
  an underpass: filter on the exact KUNSTBAUTE value (a probe filtering "not Keine/Bruecke" listed 200 stairs).
  The first v3.1 build with it still had two faults there: the two 1 m footways kept with it took the DTM, which beside
  the road is the embankment smeared under the deck (2 m over the road, 1.2 m under the rail deck: the 9 new path
  "binario" obstacles of check_level, also in the v3.0.40.1 test build), and the survey's wing walls stood 0.4-0.9 m
  into the asphalt at the four corners (the drive-free band is a quarter of the width, and the survey has no road
  polygon in an underpass). network_surface.under_walkways puts the footways on the road + 15 cm, walls.drive_free
  frees the whole width + 0.3 m of an underpass. Not built yet (fixed after the v3.1 nightly) The wing walls of the nightly zip were
  patched in place (patch_underpass_walls.py, nightly_patch_v31.yml): only the numbers of the DAE's g-pa array
  change, so the solid stays closed and nothing else of the file moves (rewriting the 1.5 GB zip takes about 6 min).
  Pushing the walls out also showed the raised footway under the deck from the road (not patched: it needs the build).
  So the nightly v3.1 zip is NOT a plain build of its commit: compare a fresh build with it knowing the Via Golf walls
  were moved afterwards. The collision is the visible mesh ("Visible Mesh Final"), so the cars hit the moved walls. The
  patch script and its workflow are left out of the release PR to main (michi's rule, PR #49: no patch scripts there).

## Railway

- railway.carve_terrain kept every vertex more than CARVE_MAX (4 m) over the cutting, also one beside the bed: a lone
  vertex of the ground on top of the wall north of the line between Caslano and Ponte Tresa (-361,-2326) stood 4.1 m
  over it, and railway.build, which took the HIGHEST terrain sample across the bed, lifted the track 2.5 m onto it in a
  few metres: rails up a ramp of sleeper steps into the wall (seen in the piano video, v3.0.40; also 5 teeth at Agno
  near 2090,0). Now the carve lowers any vertex within one terrain step of the bed, and the bed sits at most LIFT
  (0.3 m) over the median of the samples. The same max sample made the 4 tracks at Ponte Tresa station climb 1 m to
  the face of the deck over them: the covered stations no longer feed the bed's smoothing. Checked in the cloud with
  TLM_EISENBAHN printed into a workflow log (swisstopo blocked here) and railway.build run on the released level
  (rebuilt "before" matched the released sleepers to the cm). render3d.Level takes the level name from the folder
  name: a copy of the level in a folder named otherwise draws none of its meshes.
- The FLP track showed as a brown zigzag in michi's video beside the cantonale (2026-10-22): the geometry is straight
  (no rail triangle wider than 30 cm in the v3.0.40 zip, rails straight in plan); the sleepers stood 16 cm out of a flat
  bed and low sun threw the rails' shadow in steps. railway.CRIB brings the ballast up to 4 cm under the sleeper tops.
  Not seen in the game yet (PC unavailable that night).

## Bridges beside a lower road (Ticino zones, 2026-12-29)

A deck was as wide as the union of the survey's road polygons, the lower road beside it included; parapets were missing where two decks share an edge.
Rule and wrong turns: docs/lezioni/ticino.md, "A deck over the lower road beside it".
