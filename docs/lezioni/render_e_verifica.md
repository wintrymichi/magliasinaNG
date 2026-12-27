# render3d and visual checks

Where cameras go and what render3d draws differently from the game.

Moved from the old CLAUDE.md (2026-12-21). Add new lessons on this topic here, under the fitting heading.

## Cameras

- Render the in-game check points with render3d at the plan.csv pose (driver: eye 1.3 m; ext: 16 m back, 7 m to the
  right, 6 m up) before reading anything from a shot: the ext camera often stands in a tree or a roof.
- Render cameras placed along an OSM line ended inside houses; put them over the carriageway mesh, at the
  height of the mesh, and aim at the object's real position, not the planned one (it moves when it is placed).
- Game views at a Mapillary photo's pose: the pose is off by metres and the nearest AI road can be a side road or a
  yard, so a camera at "AI node z + 1.45 m" stood on a parking lot higher than the road and saw nothing of a roundabout.
  Snap to the road the photo looks along and take the height of the asphalt faces under it.
- The render tool render.py of the thread was run on a `cp -al` copy; the .ter was replaced as a new file (os.remove,
  then write) so the hard-linked original stayed as it was. Cameras placed by hand at (x, y, z) without reading the
  terrain ended under the ground twice: take z from the .ter.

- From a screenshot to its camera (2026-12-24, six of michi's): find 8-12 corners whose coordinates are known (roof corners, ends of walls,
  road markings), solve eye, yaw, pitch, focal length AND the principal point by least squares with a robust loss. The
  principal point is needed because screenshots arrive cropped, and two of six were resized unevenly (height 855 instead of 900):
  with a fixed centre the solution was metres off. Then render v3.5 from there first: if the known defects do not show in the
  render, the renderer (or the camera) is wrong, not the map.

## What render3d draws differently

- render3d views of cuts were covered by big flat grey planes: the coarse far terrain (one vertex every 12 squares
  at far=2500, lowered only 1 m) spans the cut and stands over the skin inside the near region. It is not in the
  game; for views of cut slopes lower the coarse terrain (scratch monkeypatch of Renderer._terrain, cast=False).
- render3d draws every forest tree as a big cone or crown: views of slopes in woods show only trees. Render from a copy of
  the level without its `forest` folder (cp -al, then rm the folder: the hard links keep the original).
- render3d (textured) draws many road surfaces as smooth untextured grey: in the review renders a big grey sheet in front
  of the camera is the road or a yard, not a terrain slope.
- render3d skipped every merged shape whose position (the corner of its 384 m chunk) was over 300 m from a small view:
  whole blocks of Agno came out without buildings and looked like a level bug. The margin is now 560 m.
- render3d.Renderer resolves the shapes by the level folder's name: a test copy of a level must be called
  `magliaso_pura` (a copy named otherwise renders terrain only). Use `cp -al` (hard links) and replace the files you
  change by new files, so the original level is not touched.
- render3d draws grey terrain rising in front of the roadside walls of the Cantonale that the game does not show
  (seen in every view of them, before and after): do not read it as a wall fault.
- render3d on a compiled zone (`.cdae`, 2026-12-23): it reads only `.dae`. An adapter on `cdae.read` works if it reverses
  the triangles (the .cdae winding is the other way round: without it no windows and no roads are drawn) and takes
  1 - v. The coarse far terrain fills the cuts: lower it (25 m), then a thin strip floating on the horizon is the skin
  of far slopes, not a fault.
- Since 2026-12-27 render3d reads `.cdae` itself (`_read_cdae`): no adapter needed for a finished zone, and since the same evening
  the vertex colours too: before, painted edges and doors of a swapped zone looked white. The dark posts 4 m high on pump islands were the stand-in of
  a game model it did not know: the petrol station pieces have a proxy now (render3d_models). three.module.js comes from `npm pack three@0.170.0` into MAGLIASO_ROOT/work (jsdelivr is blocked).
- A raster of triangle samples misses big triangles: two "missing" motorway decks were there. Check with an exact
  section before calling something a hole.
- render3d reads .dae only. A released level (.cdae, streamed in tiles) needs level_shapes.LevelShapes: scene rows and stream entries,
  the finest detail of each file, faces wound clockwise in the engine. Two traps of a renderer of its own: translucent materials
  (mp_wear_*) drawn opaque look like polygons on the road; useSideProjection of Rock and Bank is ignored by the game's v1.5 terrain
  renderer.
- `LevelShapes.tris` gives nothing for the collision shapes (`*_col.cdae`, in `.others`): their only full detail has size -1, and
  `cdae.finest_meshes` takes the empty one of size 2. For what the wheels stand on read every mesh of type 0 of the file.
