# Buildings and roofs

Floating roofs, roof details and posts, buildings closer to the real ones, landmarks.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Floating roofs and posts

- Floating roofs left in the v3.1 test build (2026-10-22): the 5 check_level counted were all swissBUILDINGS3D
  `Flugdach` records (station canopies at Magliaso and Caslano, the fuel station forecourt, Sessa): the survey gives
  them "walls" that are only the 10 cm edges of the slab, so `len(walls) > 0` made buildings_mesh treat them as houses
  and canopy() never gave them posts. Do not tell a roof without walls by an empty wall list: look at how far its walls
  reach under the eaves. The check could not see the other kind at all: a house's own roof reaching metres out over a
  porch or lean-to with nothing under it (the house's walls touch the roof outline). Finish step roof_posts finds both
  on the built level (roof plan minus what tall faces hold) and adds posts. A detector that tests only the outline of
  a roof flags every normal eave (0.6-1.5 m): measure the overhang from the walls, not from the outline. Facade
  plaster between windows is made of faces under 0.8 m high: a "tall faces hold the roof" test with 0.8 m missed such
  walls and stood a post along a facade (TALL 0.35 m, above the 0.27 m fascias of roof_details).
  The first runs also doubled the posts of buildings_mesh's canopies (a wide canopy left free strips between its own
  posts): roof_posts now skips every roof that has a post already, told by the post vertex colour (post_color).
  roof_posts was first put right after roof_details, before fuel_stations: its posts would have counted as walls under
  the survey canopy fuel_stations replaces. Anything new that stands on the ground goes before parking/street_life
  (they keep off the building meshes) and after the steps that cut or replace building pieces.
  Keeping posts off the carriageway MESH was not enough: build test v2 had 3 new 'edificio' obstacles (road 43 -> 44,
  paths 172 -> 174), posts under porches and yard roofs where a road or path runs with no mesh of its own (check_level
  drives the swissTLM3D line with its width). roof_posts now also keeps off the AI roads with their width and the OSM
  highways (1 m round): anything placed on the ground must test the lines, not only the meshes.
- Floating roofs (v3.1): 620 roofs of swissBUILDINGS3D have no walls at all (canopies, covered parkings, boat houses,
  platform roofs; OBJEKTART says "Gebaeude Einzelhaus", only 5 are "Flugdach"), so a kind filter finds none of
  them. 3490 more records are roofs alone too, but their house's walls are a separate record under them: tell them
  apart by the roof plan over the ground plans of buildings with walls (buildings_mesh.canopies), never by
  `len(walls) == 0` alone, or every such house gets posts and a slab.
- Finding them in a built level: union the roof faces per tile and look for faces of other materials near the
  outline that reach down from the eaves (check_level.floating_roofs). Counting "wall feet above the terrain" per
  vertex column gave only noise (chimneys, upper storeys, plinth decals): drop that approach.
- Posts are not right for every roof without walls: the cadastral survey says which are open (SOSF riparo,
  altra_parte_di_edificio: posts) and which are houses (LCSF edificio: walls along it). The unknown ones got walls
  under the roof at first, which turned a roof 12 m over a railway yard into a box across the tracks: walls only up
  to eaves SHED_EAVE m high (buildings_mesh.close_roofs). A pack made without missing_buildings.py counts 912
  instead of 620, because the survey's buildings it adds stand under 292 of these roofs: test against the built level.
- An attempt to add posts under roofs that overhang their walls by more than 1.8 m (issue #13) found 1260 roofs,
  mostly garage decks at ground level and canopies merged into a house's roof: not done, #13 stays open.

## Roof details and colours

- Roofs were a sheet with no thickness and plain folds at the ridges; tegole/metal textures of 2 m with thin, low-contrast
  lines read as one grey surface from 30 m (michi 2026-10-22, lake-shore house in the cinematic video). v3.1: finish step
  `roof_details` (rim with tile heads and fascia, ridge caps; after house_details/house_extras, which read the bare
  roofs) and new 4 m textures for coppi, tegole and metal. Costs: +931k triangles on 2.61M of the buildings (+36 %).
  A first draft of the tile colours divided the blue by the "redder" factor: blue tiles. Changing ROOF_TILE changes
  the roof UVs only in a full build: to preview new textures on a released level, scale the roof UVs too, or the
  tiles come out at half or double size. The many plain grey roofs of houses are `metal` (facades.roof_kind: grey
  orthophoto, slope < 25 degrees), not tegole: check which kind a roof is before changing a texture for it.
- Roof colours were the orthophoto median over the roof: tree crowns over a roof made 5-14 % of the roof area green
  (0165, a shed with a "grass" roof). buildings_mesh.roof_colors drops the green pixels; a roof is never green.

## Buildings closer to the real ones (edifici_veri)

- The built shapes shift their uvs by whole tiles (bng.write_dae: `T - floor(T.mean)` when the mean is over 2): the
  openings' uvs are not in 0..1, and looking them up in the atlas found no module at all (6,352 of 6,352 triangles).
  Take the fraction, and give the whole-tile shift back when writing new uvs.
- Cameras placed by rule in front of a facade (in front of its middle, 20 m out, eye height) ended inside other houses,
  roofs and walls in half the views. Put the game camera at the photo's own position and heading (the credits of the
  pack): the views compare with the photos (what michi asked) and are on the road.
- The houses a photo shows are often not the site's own: the yellow corner house of Agno (e03) and the red house of Pura
  (e18) were the next block, and the first round toned the wrong houses (the one in the site red instead of white).
  Check each site's photo against its render before and after (look up the blocks near the camera), then fix the spec.
- `bng.LevelFiles` takes a level folder, not a zip: a patch of the released zip unpacks it, runs the step and puts
  back only the files newer than a marker (`zip -@`), which copies the other entries as they are.
- Wall tones are vertex colours = tone / mean(plaster texture), the same as buildings_mesh: light pinks come out
  greyish mauve in the renders; give pinks a little more saturation than the photo's sunlit wall.

## Same house, same colour in a Ticino zone and in the Malcantone (case_auto, 2026-12-23)

- The block beside the Coop of Caslano was pale yellow in v3.5 and salmon in ti_0_m1. Same key, same register entry, same
  palette: only zones took the strong tones out of the pool for houses over BLOCK_AREA, and a shorter pool moves every
  draw, also of houses that had a quiet tone. A draw by hash gives the same result only from the same list.
  `case_auto.is_block` leaves out what the Malcantone level has (`area.malcantone()`, readable in a zone build).
- A house with as many register entries of one period as of another took `max(set(...))`: the order of a set of strings
  hangs on PYTHONHASHSEED. Never choose from a set without an order: `main_period` uses the order v3.5 came out with.
- Measured by comparing the wall colours of both zips by house centre (4,451 houses): 209 differed, 146 of them blocks. The
  new rules give the v3.5 colour for 173; 36 stay open (their v3.5 colour is not one case_auto draws, cause not found).

## Landmarks (churches, bell towers, cable car)

- Contact sheets made of CC BY-SA photos must not go into git (they are derivatives, the repo is CC BY-NC):
  they are in .gitignore, only `sheets/credits.json` is kept.
- The survey often keeps a church's roof as a separate object without walls: query buildings by their boxes,
  and take the roofs over a footprint from those objects (`landmarks.roofs_of`), or towers come out roofless.
- Round towers are many narrow facets (none wide enough for a module): use `landmarks.round_faces`. A tower with a
  lantern on top: take the eaves of its widest faces, not the median of all.
- A facade polygon can be split by a slot of a few cm (a downpipe in the survey): close it before `fits`, or one
  side of a tower got no bell chamber.
- A sacred block of the survey can hold a whole village core (Bedigliora) and the register gives it to a house:
  `landmarks.split_tower` draws its tower anyway.
- Heights stored as uint16 cm wrap after 655 m: the cable car climbs 900 m (decimetres there, `dtm_unit`).
- `bng.write_dae` subtracts the origin itself; do not subtract it again in the geometry.
- Castles of Bellinzona (luoghi.py), "untextured" pale blocks beside the stone walls (game, ti_1_3, 2026-12-23): the
  material was fine. The hand-drawn polygons ended before the walls did: the town walls and half of a tower stayed
  `bld_plaster` (a wall without windows in house plaster looks like a missing texture). Look up the material of the
  block in the zone zip first. `luoghi.follow` now goes on along every wall that touches the castle and has no window or
  plinth; a part behind a gap needs a polygon in `more`. Rims of roofs (roof_details) are wall material too: without
  the height test (FASCIA) the walk crossed from the Murata to the eaves of a house.
- The survey's false slab over the Murata still stood at both ends (a 30 m stump over the road): `false_above` compared
  with flat tops only, and a wall walk that climbs is a pitched roof (`bld_roof_tegole`) in the level.
- `landmarks_preview.py --before` must also switch off `landmarks.USES`, or the "before" shows the new details.

## Other

- Check winding/orientation when placing text or UVs along an outline: the fuel station fascia text was
  mirrored on outlines that ran the other way.
- Not bugs of the data, checked before changing code (keep them out of the next visual check list):
  "canopies on posts without a roof" are canopies whose roof and underside are there (render3d and the DAE): seen
  from a road 1-2 m under their eaves the slab is edge-on and only the posts and roof_details fascias show.
  "Trees on the road edge" (0304, 0321, 1040): no forest item stands within half width + 0.5 m of an AI road
  (1 on the whole map); the shots had trees between the camera and the car. Buildings "on the carriageway" are
  swissBUILDINGS3D houses at the edge of village lanes whose AI road is as wide as the lane (3,802 wall vertices
  inside the AI widths): moving houses is wrong, the AI width would be the thing to narrow. "Sunk" buildings checked
  (0341, 0403) are low sheds and houses built into the slope; telling a raised terrain from a hillside house needs the
  DTM, which the cloud cannot download.

## Town facades in relief from photos (facciate.py, lugano_*.py, 2026-12-23)

- Commons, Mapillary, Openverse and Flickr answer 403 in the cloud container: `foto_libere.py` runs in
  `foto_lugano.yml` and puts zips with author and licence of every photo on a draft release, which curl can fetch.
- A front laid on a kept building (KEEP_WALLS) covers the wall, not what the shell itself has in front of it: the Hotel
  Palace kept its concrete balconies and the arcades some window frames. `facciate.building(..., balconies=True)`
  (`shell_outline()` in case_kit) cuts what stands more than 5 cm out of the wall.
- Letters and iron railings look like black boards in render3d until `opacity_maps` has run: run it on the copy before
  judging (it is a later FINISH step, the build is right).
- `Mesh.blob` is a lumpy shrub: for globes and boats pass a generator without noise (`lugano_lago.Smooth`).
- `case_kit.run_step` parses every building shape of the zone (60-80 s): a group that cuts nothing passes `near=0` (10 s).
- The edge of the quay from a terrain contour (271.5 m) lay up to 2.5 m out in the water: under the lake walls the terrain
  slopes. Take the crest (the last point before it falls 0.3 m), or railing and benches sink out of sight.
- Tree rows measured on the orthophoto fell on the level's carriageway: its AI road is up to 4 m nearer the lake
  than on the picture. Place rows by their distance from the quay and test them against the AI road widths.
- Forest files of a `cp -al` copy must be replaced (tmp + os.replace), never appended to: appending writes into the original.
- The facades were measured on the October build of the zone; the December build has the same houses with walls up to
  0.55 m further out, so the old front stood before the new one (Palazzo Civico, the houses east of the square), although
  the log of the step looked right. `facciate.building` now moves such wall vertices back to the facade line (`push_back`,
  up to 0.9 m). Render the built zone, not only the copy the step was written on: triangle counts do not show this.
- A built zone holds `.cdae` only: for render3d write the ones near the camera back to `.dae` (`cdae.decode`,
  `finest_meshes`, `mesh_arrays` with the winding reversed and v flipped, `MeshBuilder.write_dae(orient=False)`).
- facades.facade_polygon got a facade group without triangles in the Ticino zone ti_m3_5 (texturing.facade_groups can leave one empty) and
  stopped the whole build after 10 minutes with "linearrings: Input operand 0 does not have enough dimensions". It returns None now.

## The cross of Bedigliora at the wrong junction (2026-12-18, moved 2026-12-24)

- michi asked for a cross "in the middle of the junction below the scuola media, where the zone 30 starts"; it was put on
  the bend at the school's yard (-1738, 1601). The right junction is 180 m further down (-1780, 1778). Cause: the aerial
  photo was fetched only for 110 m round the first guess, so the real junction was outside it, and the guess was never
  checked against the clue ("ZONA 30"). When a place is described in words, list ALL the junctions near it from
  dati/osm_area.json.gz, fetch the ortho of each candidate (site_photos.py) and look for the clue there. The ortho of the right
  one showed the real cross's shadow, its island and the ZONA 30 paint.
- An object put in a lane makes ai_graph close that road to the traffic (gatedRoad) without a word: the school's road had no
  traffic from v3.3 to v3.5. Look for the road in the step's report ("blocked") after adding something on the asphalt.
- ai_graph run again on the released v3.5 changes about 90 roads all over the map: for one local change edit the AI roads in
  the step itself, do not rerun it.

## Piazza Dante a Lugano (2026-12-25, passo `piazza_dante`)

- **La chiesa disegnata a memoria era sbagliata.** Il primo giro aveva una facciata a due ordini; la foto libera di Sant'Antonio mostra un ordine
  solo, con il timpano largo quanto la facciata, e mattoni anche sui fianchi. Il confronto fianco a fianco (render accanto alla foto) va fatto per
  OGNI edificio prima di consegnare, non solo per quello chiesto.
- **Il ritmo si conta sulla foto.** La vetrata aveva 14 colonne per 9 file: contando i vetri nella foto sono 10 per 8, e il manifesto e
  l'insegna sono andati a posto da soli. Contare le campate prima di scegliere il passo.
- **Portico vero sotto una casa del rilievo:** i muri del guscio sono quadrilateri alti dalle fondamenta alla gronda, quindi non si toglie solo
  il piano terra. Si taglia tutto il muro su strada (`Open.shell_outline`, 0,35 m dentro) con ZHI appena sotto il tetto e si ridisegna fino in
  cima. Restano i muri arretrati dietro il filo e quelli trasversali: cercarli nel guscio e tagliarli (`CUT`) o coprirli.
- **Il fianco di una facciata taglia anche la casa vicina.** `outline()` arriva 2,2 m davanti al muro e `push_back` sposta i muri fino a 0,9 m: su
  un angolo rientrante spariscono le finestre della casa accanto. Li' ZLO = ZHI = 1e6 e niente `push_back`.
- **Le finestre del guscio (`bld_openings`) restano con KEEP_WALLS** anche dentro `outline()`, che toglie solo le aggiunte (persiane, rilievi):
  coprirle con un rivestimento 15 cm piu' avanti.
- Con l'ambiente di una zona (`MAGLIASO_ZONE`) `test_nothing_outside_lugano` fallisce per costruzione: far girare i test senza quella variabile.
- `perf_view.py` con l'occhio a pochi centimetri da un muro va bene finche' il muro non prende spessore: dopo una facciata nuova (0,32 m) la vista
  finisce dentro. Tenere le viste a 1 m dai muri.
## The houses of a city (citta.py, 2026-12-25, michi: "Capisci come sono le strutture a Lugano, e in base a quello modella tutta la città proceduralmente")

`facades.py` and `case_auto.py` dress every house as a village house: in Lugano blocks of eight storeys had shutters, windows at random and orange walls.
`citta.py` writes the walls of 3,110 larger houses anew; volumes and roofs stay the survey's, small houses stay with `case_auto`.

**What Lugano looks like** (about 3,300 free street photos of ten quarters, Mapillary, plus the federal register for year, use and storeys):

| Kind | Years | Seen in the photos |
|---|---|---|
| borgo, palazzo | to 1945 | pale stone ground floor, tall windows with stone surrounds, green or grey shutters, string courses, cornice, small iron balconies on the axis; yellow, ochre, salmon |
| dopoguerra | 1946-60 | plain plaster, square windows, roller blinds, stacked small balconies |
| condominio | 1961-80, the most common | long balconies with solid, metal or glass parapets, awnings, white floor edges, some brick |
| mattone | 1981-2000 | brick or stone panels, dark frames in a grid |
| nuovo | from 2001 | windows from floor to ceiling, glass balustrades, white and grey |
| ufficio | any after 1945 | ribbon windows or a deep grid, glazed ground floor |

- **Another city**: its box in `dati/citta.json`, its buildings in `dati/citta_gwr.json.gz` (`citta_dati.yml` makes the extracts of the zones, columns as in the file), then the step on the zone.
- **On a finished zone**: `swap_buildings.py ROOT --steps citta` (4 min; `swap_buildings.yml` too). It is made once, from the old walls: a second run needs a
  fresh zone. After the hand-made steps, so their houses are gone from the shells; outlines not yet in `luoghi_ticino.json` go under `leave`.
- **Weight** (eight views in the city, buildings only, 70 degrees, 2.3 km): triangles 0.90-1.64 M before, 0.61-0.90 M after; draw calls 206-283 before,
  274-375 after. All pieces of all houses: 9.5 M near triangles in, 13.3 M (all levels) out. Not measured in the game yet.
- **Colours**: 5 to 11 tones per kind chosen by eye from the photos, never the measured tones. Small houses in the city keep their hue, chroma at most 0.42.

Errors on the way:
- Windows missing on whole sides: the neighbour test read the roof heights, and eaves reach 2.5 m out here. Roofs count only over the plans of the houses.
- The register extract had no `gbauj` for some records (KeyError): every field may be missing.
- Brick reveals round the windows of a plastered ground floor: the reveal takes the material of the wall at its own height.
- `bld_ashlar` for the ground floors came out as dark rubble (texture mean 0.59, the tint clips at 1): drawn stone panels instead.
- Bays with a shop front where the glazing did not fit (sloping ground) stayed blind: they get a normal window.
- Neighbours of hand-made houses were left out because their plans touch: a house is left alone from 20 % overlap on.
- Renders taken while the step was still running showed floating roofs (walls out, new ones not in yet). Wait for the end of the log.
- One process took 129 s to sort the houses: plans, facades and tiles run in a fork pool now.
- Tiles of 128 m with the walls' own materials at every distance: three times the draw calls of the old houses (624 for 206). Tiles of 192 m, and from 200 m on
  everything but the railings on one material (the picture of the storeys, whose white takes the wall's colour).
- A gable under a glass vault vanished: the survey has it facing inwards. `bld_plaster` is drawn from both sides, the new brick and panels were not.
- The relief step closed some walls with plaster pieces (over 3 m2): they went with the trim. They stay now, in the house's tone.

**Locarno, Bellinzona, Mendrisio, Chiasso** (2026-12-27, michi: "vai"): the same seven kinds fit, checked by eye on free street photos of nine quarters
(`citta_dati.yml`, draft `foto-citta`).

| Zone | City | Houses | Triangles out (all levels) | in: near / middle / far | Objects in a view, before and after |
|---|---|---|---|---|---|
| ti_m1_2 | Locarno, Muralto, Minusio, Losone, Ascona | 1,892 | 7.52 M | 4.93 / 0.86 / 0.33 M | 130-284, 148-471 |
| ti_1_3 | Bellinzona | 608 | 2.43 M | 1.61 / 0.25 / 0.10 M | 126-236, 134-289 |
| ti_1_2 | Ravecchia, Giubiasco | 687 | 2.64 M | 1.80 / 0.32 / 0.11 M | 173-253, 194-324 |
| ti_2_3 | Bellinzona east, Arbedo | 319 | 1.15 M | 0.72 / 0.13 / 0.04 M | 75-193, 76-203 |
| ti_1_m2 | Mendrisio, Balerna | 703 | 2.23 M | 1.68 / 0.27 / 0.11 M | 243-260, 258-308 |
| ti_2_m3 | Chiasso | 410 | 1.84 M | 1.27 / 0.21 / 0.07 M | 110-174, 117-198 |

Renders only (`perf_view.py compare`), not in the game. The views have fewer triangles nearly everywhere (up to 16 % less) but more objects.
- Bellinzona lies in three zones (ti_1_3, ti_1_2 with Ravecchia and Giubiasco, ti_2_3 with the east side): look where the houses of four storeys lie in the
  register before drawing a box. The slices cut every shape at the edge of the core, so on an edge inside a city both boxes reach 80 m over it, and on an
  edge where the next zone has no box the box ends 40 m before it: otherwise a house on the edge is half new and half old.
  Checked on Bellinzona: within 8 m of both edges the two zones make the same triangles but for 1 %.
- Balconies met over the old lanes of Ascona (4 m wide): none where a house stands within 6.5 m in front (LANE; 4.5 m for the small iron ones, LANE_AXIS),
  and none on the first three storeys where any house, however low, stands within 5.5 m (NARROW; 9 m for the first storey, FIRST): the first rule let them hang over a lane beside an annex.
- Blank walls along sloping lanes: the storeys are laid out level, the ground is not. Bays without an opening at the eye's height get a window that follows
  the ground (`street_windows`), and no window starts less than 0.7 m over the ground (the paving lies over the .ter: they looked sunk).
- The Collegio Papio with its church tower came out orange with shutters up the tower: the record with the most storeys was the school's. A church or monument
  record anywhere in the plan keeps the building as it is.
- Larger tiles for fewer draw calls: not worth trying, the slices of the whole Ticino cut every big shape into squares of 192 m again (region.SPLIT_M).
- A block of eight storeys in Chiasso had one front of 62 m without a window: the rim of its flat roof stands 3 m out and is a wall in the survey, so the plan
  of the house reached over its own street and the roof there counted as a neighbour. `footprint` takes the walls that come down. The first guess (walls that do
  not quite meet give the convex hull as plan) was true for 16 of 596 houses, coarser grids close them now, but it was not this fault: print the heights in front
  of the wall before writing the fix.
- Again a render while the step was still running (whole streets without walls). `grep "BUILD DONE"` first.

## Tones from the open photos (street_survey, 2026-12-30)

- A colour read off a photo is the wall times the light. street_survey.py divides by the asphalt of the same photo (a
  neutral grey of known brightness) and keeps the commonest colour of the plaster, not the mean (windows, shade). The
  pose must be fitted to the scene first: with the services' own poses, metres off, the colours had to be thrown away
  (mly_facades.py, 2026-12-21).

## The generated houses closer to real ones (house_looks.py, 2026-12-31, trial on ti_1_5: Biasca, Iragna, Pollegio)

- What looked wrong before, on the finished zone: neon orange and pink plaster (the aerial photo's colour taken as it is),
  one rough plaster on every house, slab roofs as a beige and blue patchwork, the same river stones on every stone wall, bare
  eaves, big fronts without a window. The step works on the finished `.cdae` shapes, so it needs no new build of the zone.
- The textures are made from CC0 photos by `house_photos.py` and keep the **mean colour** of the ones they replace: the
  vertex colours are "tone / mean of the texture", another mean shifts the colour of every house. A mean over 4 million
  float32 values came out wrong (215 instead of 227): sum in float64.
- A finished zone has no register data: old or new is guessed from the shutters and windows of case_auto.
- Orange houses that are still orange in the centre of Biasca are places made by hand (`case_auto.skip_regions`), not a
  fault of the step.
- Saturation limits too low turned every orange house into the same brownish pink; the limits by hue are in `CHROMA`.
- A house with no upright wall gave `dirt()` an empty array (crash): every part has to accept a house without walls.
- `citta.py` finds its walls by the name `bld_plaster`: it must run before this step, and `swap_buildings` on a zone that has
  the new look needs the step again on the swapped houses.
- The material names begin with `bld_`, which `zone_names` leaves alone: the region stores the pictures once. A new surface
  needs its mean in `farbld.TEX_MEAN` and its name in `farbld.WALL`, or the far houses take the wrong colour.
- render3d draws a finished Ticino zone too (textures, normal maps, sun and shadows; no orthophoto needed): `three.module.js`
  comes from `npm pack three@0.170.0` where jsdelivr is blocked. perf_view has no shadows and hides the relief.
- The newest finished zones are on the draft `ticino-zones-swap`, not `ticino-zones-v39`: the city blocks of citta.py are only
  there. The step ran on ti_1_7 (Olivone, 31 s) and ti_1_0 (Lugano, 123 s, 1.78 million triangles in the zone) too.
- The build knows a roof only by its colour, so the slab roofs of the upper valleys were grey tiles: `slab_roofs`.
- Every vertex of buildings/house_looks carries the plan centre of its house in the second uv, for games that break one house.
  `cdae_cut.py` dropped the second uv at tile borders (fixed by the exporter's thread).
- Two render3d scenes of Lugano at once run a 15 GB container out of memory: one at a time.
- Seen in the Godot game on ti_1_5 (tests/look.tscn on the cloud's software Vulkan; near, 100 and 300 m, 14:00 and 22:00): colours,
  surfaces and lit windows are right. The first version drew 11-15 % more pieces by day in the same views: every new material of a
  shape is a draw call more in every pass. Now a shape has one smooth plaster besides the old one, frames lie on the atlas.
- Not checked yet: the look in BeamNG, and the FPS.

### The parts modelled in Blender (house_parts.py, 2026-12-31)

- `beamng/blender/house_parts.py` models the kit without a window (`pip install bpy`, Python 3.13; download.blender.org is blocked in
  the cloud, PyPI is not) and writes `dati/case_pezzi/parts.npz` in ten seconds; `--sheet x.png` draws every part. `import bpy` must
  come before `import bmesh`. The build reads the .npz only.
- The parts are drawn with the window atlas (new cells for granite, plaster, boards, slabs, tiles, cloth), so they cost no draw call.
  Their triangles do cost: see the numbers below. The most repeated parts (corner stones, mouldings) must be the plainest.
- **Never compare planes by n . p in level coordinates.** 40 km from the origin the last bits of a normal move `n . p` by metres:
  one roof slope fell apart into single triangles and 320 lived-in houses had 75 slopes. Measure from a point of the house.
- **A roof is not of the wall triangle nearest to its middle**: big slopes went to the sheds and chimneys beside. `roofs_of`
  gives a piece of roof to the largest plan under it.
- The build gives a chimney to few houses (52 stacks for 750 pieces of house in Biasca): `more_stacks` adds them. On a hipped roof the
  first place tried is often outside the slope: several places are tried.
- Half of the garage doors had a window with shutters and flower box drawn over them (791 on ti_1_5): facades.py put both on
  the same bay. The step takes the window away in case_auto, extras and relief; in `bld_openings` the module of a window is as wide
  as its shutters (2.3 m), so only the height tells it from a garage. facades.py itself still draws both.
- A string course through windows of another height leaves scraps of moulding: only walls where 80 % of it is free get one.
- Balconies of case_auto overlap each other: brackets and awnings keep a distance from those already there.
- Pink balcony slabs on green houses: slabs of the survey are bodies of their own in the building shapes and got a tone of their own;
  the ones of case_auto lie beside them. Both are cement grey now (`cement`).
- Cost on ti_1_5: 1.21 million triangles in buildings/house_looks (0.42 before the parts), 166 MB of .cdae (46 MB zipped before the
  parts were made plainer), 55 s for the step. Lugano (ti_1_0) took 250 s and 5.2 million triangles with the first, heavier parts.
- Lugano has little room in the Godot game (RTX 4070, 2560x1440: 112 fps mean, 53 in the worst 1 %, before the parts). So: small parts, dirt and
  rafters end at 75 m, the big parts at 130 m, plain stacks and dormers at 600 m; the window atlas casts no shadow (`castShadows`
  false). Busiest tile of Biasca: 14,383 triangles and 4 materials near, 6,249 and 2 from 75 m, 769 and 2 from 130 m. The middle level costs disk:
  217 MB of .cdae in place of 166.
  Measured on the main PC with these levels (mean / worst 1 %, old against new houses): Breganzona 124.3 / 72.2 against 123.6 / 72.9 fps, lakeside
  118.8 / 85.9 against 117.8 / 84.4; 2 to 3 % more draw calls.
- Flower boxes hung on garage doors (about 15 in Biasca) after the windows over the doors were taken out: some had no window any more, so the box
  of a removed window did not find them. Flower boxes are now looked for in front of the doors themselves (`Openings.before_doors`). Seen only in the
  Godot game, not in render3d: look at new houses there too.
- Roofs like spires on small buildings (a pink house 5 m wide with a gable of 13 m near Porza, 2026-12-31): made by `missing_buildings.py`, which took
  the ridge from the 97th percentile of the surface model, and a tree over the footprint gave it. Now `steep_roofs.lower_ridge` caps it for the
  next full build, and `house_looks` presses the same gables down in finished zones (roof, gable walls, collision; windows and chimneys above go).
  First try flattened a belfry (2 m2) and a villa with real steep gables: a gable must have 8 m2 and walls of 2 to 10 m, or a rise over 3.5 times
  its half width. Towers with walls over 10 m stay, some of them are trees too. The far houses (farbld) keep the old shape until a full build.
- **Blind buildings (michi, 2026-12-31: the block of flats beside the railway at Agno, "ci sono diversi edifici così fixxali tutti").** About one
  building in five had openings on less than 2 % of its walls. facades.py leaves out every opening that does not fit its rules, and a wall
  drawn as several planes, a slope or a lower wing in front is enough for none to be left (why this block of 2014, class 1122, got none was not
  found: its record is only in the build). `blank_fronts` did not help: it skips plans over 700 m2 and gives barn windows where it knows
  nothing. Now `blind_fronts.py` gives such a building a front by its use from the federal register (`dati/registro_ticino.npz`, made by
  building_register.yml, because the finished level no longer has the register). Learned on the way:
  - `Roofed` knew only *whether* there is a roof in front of a wall. The house's own lower wing counted as a neighbour, and the storey over it stayed
    blank. It keeps the height of the roof now (`over(P, z)`).
  - A curved front is a row of narrow planes: a minimum width for an opening leaves all of it blank. One pane per plane.
  - In a try on one zone look at the buildings that got *few* openings for their size, not at those that got many.
  - What stays blank on purpose: under 14 m2, walls under 2.1 m, tanks and silos, towers, walls with neighbours all round, parts of other houses, and
    the places made by hand (their own models carry the windows, so the plain walls behind them look blind to a count).
- **Slits in the walls (michi's picture of Via Zurigo, 2026-12-31).** Not a fault of the picture's one building: `citta.py` gathers wall
  triangles up to 8 cm off a plane into it, so at every step of a front the return ends some cm beside its neighbour and the sky shows
  through over the whole height. `close_walls.py` puts a strip there, in the wall's own material and inside the shape, no draw call more:
  15,162 in ti_1_0. The first search gave 63,920: the flat window frames stand 2.5 cm before their wall. So 3.2 cm counts as touching, and
  edges under 2 m are trim. What is left (741) is 1 m high and about 5 cm wide, along sloping edges.
- **The black tower open at the top (Centro Bettydo).** The roof kit asked only at the middle of a roof's edge whether a lower roof lies beside
  it; an edge of 40 m beside a low wing of 15 m got no wall. `BY_PIECES` asks every 20 cm, for this building only: other houses made by
  hand keep their walls.
- **The yellow strip on the pale palace of Piazza Indipendenza.** A side given as `None` in `wrap` leaves the survey's wall as it was. The other
  18 such sides in the hand-made modules were not looked at.
- **Counting (`house_faults.py`).** Runs before and after a swap (fault_count.py), 15-30 s in ti_1_0. A count by window area alone called a hall
  with one gate still blind (12 of 720 m2 is under 2 %): a new opening of 1.5 m2 counts as a front. ti_1_0: blind 2,151 before, 219 after (most
  are fronts where no opening fits), slits 15,162 and 742.
- **The relief of the fronts was half the triangles of a street.** Tiles of 512 m with one level, 4.3 million triangles in ti_1_0. A coarse level in
  the same tiles would not have helped, a tile that big is never far. `relief_tiles.py` cuts the small parts into tiles of 256 m that end 80 m past
  their edge and leaves parapets, stair heads and air conditioners in the big ones: at four places of Lugano about half the triangles or less in
  reach (at twice the paper distance), no more draw calls. The names have a `t`: two old `.dae` stand beside the `.cdae`, and a
  `.cdae` of the same name could be taken for their compiled copy.
- **Pale cubes on the hills.** The far level has no shadows, frames or plinths, so its walls were lighter than the near ones: 0.88 of the colour, 0.62 at
  the foot, in house_looks and in `beamng/ticino/farbld.py` (the base: shows only after ticino_all ran). The effect is modest.
- **Fronts with depth (michi on the picture of Magliaso, 2026-12-31: the houses "so simple and horrible").** `deep_windows.py` cuts a hole for every
  opening of case_auto into the near level of the wall and moves the picture 15 cm in; the inner sides of the frame and the sill, already
  there, are drawn out to it as the reveal. About 11 triangles an opening, no material more. Mistakes on the way: the wall lies 3 to 4 cm
  behind the picture, not 1 (only 22 of 1,723 openings were found at first); a dark plate 2 cm behind the picture flickered through doors,
  now 6 cm; the picture must stay before the wall in the coarser levels, which have no holes.
- **Plinths (`plinths.py`)** stand 4.5 cm out, meet at corners and go 15 cm into the ground. The painted band ran on behind the doors: once the
  doors went back it showed, with its dirt, across them, so bands and dirt now stop at an opening (`Holes.runs`). They weighed too much in
  Lugano (352,000 pieces of 2 m): pieces are joined where the ground is even within 4 cm.
- **house_looks again on a level that has its first version.** `version.json` in its folder says which one; a level without the file has version 1. The
  step gives the surfaces their old names back, removes its group and runs. Colours calmed by version 1 are not calmed again; the
  Malcantone, which version 1 left alone, gets everything. Tried on ti_0_4 of ticino-zones-swap.
- The counter of the slits then found 23,233 in ti_1_0: the edges of the door holes with the dark plates behind them. It leaves the plates out now
  (872). A piece of plinth without width stopped the step in the whole zone, not in the small box it was tried on: run a whole zone before a
  hand-over. Cost in ti_1_0: 613,000 triangles for 59,864 openings, plinths 0.63 to 0.91 million, house_looks 5.9 million; 330 s on 4 cores.
- The generated houses inside the Malcantone are made new too since that evening (`left_alone` is only the places made by hand).
- **"ma non cambia niente", "sono troppi uguali le case" (michi, 2026-12-31).** Frames, dirt and photo plaster are not seen at 20-30 m on a phone. What is seen is
  shape and big colour: `house_looks` version 3 has windows 21 cm deep, shutters as leaves that stand open, ajar or closed in one tone a house
  (`house_face.py`), portals with arch and keystone, string courses, windows in blank stretches over 3 m, pots, bins and benches at the door.
- **Half of the houses had never been dressed.** case_auto left the flat pictures of `bld_openings` and the relief boards on them, on michi's street at
  Magliaso too, so a change to the openings did nothing there. `undressed.py` reads those pictures; the step draws them as real windows and takes
  the pictures and their boards off (57,000 in ti_0_m1).
- **citta version 2: neighbours unlike.** The style of a town house is still drawn from its place; if it looks like a house within 26 m
  (`citta.unlike`), it is drawn again up to a few times. Ground floor, top floor, fields, pilasters, awnings and roof edge vary on their own. The step can
  run again on a level that has version 1: the old walls are kept in the collision shapes `bld_*_col.cdae` (`lost_walls`).
- **Slabs and bricks have their look in the material's name** (`citta.LOOKS`: five of each). The Godot shader first chose a look from the vertex colour,
  but the six old stone tones all fell on the same one. A new name must be known to `farbld.py` (WALL, TEX_MEAN) and `close_walls.py`, else the far
  house loses its foot; the test of the far house found it.
- **Lugano did not fit into 16 GB.** The parts of 23,000 houses as Python lists took 5.3 GB in the main process and four workers beside it were killed. The
  parts now travel and wait packed (`Quads.packed`) and each tile is unpacked, drawn and written by a worker. A killed step leaves a level half
  changed: start again from a fresh copy (a second run on it gave 5,544 "blind" homes and no shutter at all).
- The search for windows on garage doors compared every window with every garage door: 186 s in Lugano, now a tree.
- What the house parts cost (2026-12-31): 17.7 million triangles in Lugano, but only 0.4 of 26.6 million in range round the centre in the
  Godot game, and fewer draws than before: the cost is memory and the arrival of tiles. A Godot tile lets go of its fine levels away from
  the car (`world/levels.gd`); BeamNG keeps a whole shape as far as its LAST level reaches (`view_dist.py`, `objects.VIEW_K`), so one far
  level of flat panes kept every pot and lamp 5 tiles out. Hence two shapes a tile (`tile_work`): the parts end at 130 m (2 tiles), the
  panes and flat shutters at 600 m. Both lie at the same places at every distance, so a part that is let go early leaves no hole.
  A shape of a few panes has a small radius, and with whole pixel sizes the distances go wrong (a lone window was gone at 68 m instead of
  600; found by the exporter thread in ti_0_m2): its bounds are widened to `LEAST` (`cdae.encode_details(least_radius=)`).
- Thin dark outlines on the walls beside some windows were the narrow sides of case_auto's open shutters: the step took away the fronts
  (found by their cell of the atlas) but the rims lie on another cell. `house_face.rims` takes what lies inside the old leaf's box. A ray
  through the pixel of the picture against the level's triangles names such a leftover in seconds.
- A counter has its own list of names: `house_faults` counted 8,312 open slits in Lugano where 793 are, because it compared the names of
  the walls one by one and did not know bld_panel_* and bld_brick_* (close_walls goes by the start of the name). A new material name: grep
  for every list of wall names, the counters too.
- `blind_fronts` counts the area of the openings. A painted window counts with its shutters and frame, a real one with its pane only, so
  the number grew (226 to 303 in Lugano) with the same windows on the walls: about half of the 303 have some. Of the large ones looked at, most
  are greenhouses and garden terraces; one big house under trees (level 5568, 794) is really blank, its walls stand under the eaves of
  other roofs where the rule puts no window.
- **Shop windows (2027-01-01).** michi on the drawn ones: "che merda quelle texture". Flat drawings on a pane stay flat however fine they are. Now 35 rooms are
  built and rendered in Blender (`beamng/blender/shop_scenes.py`, CC0 models), and the Godot packs show them with depth behind the glass
  (`godot/export/shopwins.py` after `marks.py`, `shaders/shopwin.gdshaderinc`). The zones stay as they are: the step finds the drawn cells in the
  exported package by `shop_cells.json` (place and colours of each cell). For BeamNG: `shop_pictures`, below.
  - A changed atlas of a place by hand moves the cells: then the step says "other pictures than in shop_cells.json" and leaves them. Add the new cells there.
    That is why the frieze of `lugano_indipendenza` is no longer placed but still drawn in its atlas.
  - The uv of the new zones carry whole numbers over the place in the atlas: without taking them off, not one window and no sign was found.
  - Planes sorted by a rounded distance put the two halves of a window in two planes (1 in 30 windows was left out without a word): group by gaps.
    Zones are cut by triangles, so half a window can also stand in the next mesh. Count what is left over, do not trust the number of what was found.
  - The same picture three times under one sign (three red cars) looks worse than three drawings: kinds that fill several windows need several scenes.
  - Painted hills on screens and posters were the last thing that looked drawn: they are crops of our own game pictures now (`shop_views/`).
  - After new scenes the textures must be imported again (`godot --headless --import`), or the new layers are black.
  - Half of the "AFFITTASI" signs were mirrored: a mirrored room is a cheap second one, but not where something is written (`shopwins.WRITTEN`).
  - **In BeamNG** (step `shop_pictures`, prepared 2027-01-01, in no zone yet) the same renders go as flat pictures into the cells of the atlases
    (`shop_flat.py`). Tried on ti_0_m1: 68 windows in 17 atlases, 73 shapes changed in nothing but material names, a second run does nothing.
    There the sign over a window is not read, the cell says what is sold: the chemist's had clocks, so cells got their kind in `shop_cells.json`.
    The buildings by hand have no emissive picture, so their windows stay dark at night. Not looked at in the game, only in render3d.
    An overlay of a region slice has no shapes: the step needs a whole zone.
- **Signs nobody can read (2027-01-01).** "Autosalone Tornante" on the yellow palace: pale grey letters, 0.2 m high, on grey stone. `hand_signs` gives an
  invented name the ink the old letters had and knew nothing of the wall. Now `sign_walls.py` sends a ray from the letters to what is behind them. Measured in
  Lugano: 13 of 36 such signs had a contrast under 3.5.
  - Only recolouring was tried first: dark letters on a middle grey wall look no better than light ones (2.8 against 2.7 in the picture, whatever the formula
    says of the plain colours: joints, shade and haze eat it). So on walls of a middle tone the sign gets its board.
  - The faces of a compiled shape turn so that their computed normal points INTO the wall; the uv carry whole numbers; a big shape's finest level can be cut
    into several meshes. Each of the three alone made the search find nothing.
  - Signs a zone has from the round before are neither the module's drawing nor today's: `hand_signs.before` draws them, or they count as unknown.
  - The boards of generated shops: white on pink or pale blue (ice cream shops), fast food and bicycles were under 3.5; `shopfronts.board_ink`, and `sign_names` mends finished zones.
- Do not compare the draws of two packs before checking that they hold the same tiles: an old trial pack (276 tiles against 393) looked a
  third cheaper.
- The underside of a window sill is NOT a hidden face: from the street one looks at it from below. It was dropped as hidden and every sill
  got thinner; found by the difference of two pictures of the same view.
- With MAGLIASO_ZONE set in the shell two tests that expect the Malcantone fail (test_finish_guard, test_mendrisio_fixes): run pytest without it.
- One index into a flat box (`box[0]` for `box[:2]`) painted plaster on every dormer window: look at each kind of part from close by
  (a camera per kind, set from the placed parts) before looking at a street.
- **The houses of michi's two pictures (Pensilina, Melide; 2027-01-02, citta 3, house_looks 4).** What made our fronts untidy was not one
  fault but many small differences inside one front: shutters at any angle, French windows that open on nothing (their sills out of line), a
  closed pair in flat brown, light shutters that vanish on a pale wall. So: variety between houses, none within a front.
  - `undressed.even_rows`: a French window with no balcony under it, among ordinary ones, gets their height; its top stays.
  - `round_domes.py`: a dome of swissBUILDINGS3D is a cone with a knee. Looked for by its height from above. Three traps: the roof steps lay tiles in
    relief, so the faces are not welded and no "component" of the roof can be used; the highest sample of a ring of radius lies at its inner edge, which alone
    makes every hipped roof "bulge" (92 false domes in Lugano, 1 after correcting it); unique() keeps the first of a cell, not the highest.
  - A mesh that gets vertices needs them in tverts2 and tangents too: `deep_windows.grow` and `lean`, never by hand (IndexError in the next step).
  - Shutters hang JAMB further out, so the stone frame shows between window and leaf.
  - The glass of balconies was an opaque dark metal. It is see-through now, in both materials (mp_auto_glass, mp_citta_glass); `Sheet.add` put every material
    of the far levels on the white of the storey picture, the glass too.
  - **The same step on two builds of a zone paints other houses.** The dice of citta go over the neighbours in order, so a zone that lacks some houses
    gives another colour to all that follow. My copy had only `ti_1_0.zip`: the collision shapes and walls are in `ti_1_0_part2.zip`. A swap starts
    from the FIRST tag of zones_release.txt (ticino-zones-v40 now): only there the dice fall as in the coming round (3,039 houses, the same number as in
    the log of the swap). Compare before and after only on a copy of the same zone; an hour went into a brown tower that was white in the game.
  - **house_looks is not made again over versions 2 and 3** (they take the flat windows away and cut the wall open): tried on a zone of the swap, Melide had black
    holes for windows. The step refuses such a level now; a swap is not touched by this, it starts from the last full build.
  - Plaster that has come off and mended pieces are gone from the game's shader altogether: kept for the oldest houses only, they were still the first thing
    one saw on the tall house at Melide, which michi's picture shows clean.
  - **Black lines on the round tower at the Pensilina** (seen on the PC, 2027-01-02). First guess: holes lower than close_walls' 2 m; looking for edges of
    20 cm gave ten times as many strips in Lugano (about 140,000) and the same lines in the picture. What it was, found by sending rays through the
    pixels of the line and listing the triangles round the place: the slit is a wedge, 15 cm at the foot and nothing at the top, and the strip that closed it had
    an upright far side, so a saw tooth stayed open at every step; below 3 cm the slit counted as closed. Strips may lean now (one trapezoid a wedge),
    wall against wall closes from 6 mm, and a free edge that leans up to 10 cm a metre gets a strip too. About 42,000 strips in Lugano instead of
    14,000 (counted on every eighth shape): 0.3 % more triangles. Ask the geometry first, then change the rule.
