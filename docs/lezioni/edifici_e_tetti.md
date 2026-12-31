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


## Tones from the open photos (street_survey, 2026-12-30)

- A colour read off a photo is the wall times the light. street_survey.py divides by the asphalt of the same photo (a
  neutral grey of known brightness) and keeps the commonest colour of the plaster, not the mean (windows, shade). The
  pose must be fitted to the scene first: with the services' own poses, metres off, the colours had to be thrown away
  (mly_facades.py, 2026-12-21).
