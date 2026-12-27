# Ticino nightly (experimental)

**All of Canton Ticino as one streamed BeamNG.drive level**, from Chiasso to the Gotthard, rebuilt with the detail of the
Malcantone map. This version was tested in the game on 2026-12-27 (Ultra, RTX 4070): no crash, loaded in about 20 s. Standing in
the town centres it runs at 57 (Locarno) to 86 fps (Chiasso), Piazza Indipendenza in Lugano at 66 (40 before); driving on the A2 past Lugano at
85 on average (97 in the last version: there is more to draw now), also at 230 km/h, with no frame over a tenth of a second. Hill climbs start, the clock runs and the checkpoints count; nobody has driven one to the finish yet. Only a part of the places
has been seen in the game, so expect missing pieces and bugs.
The Malcantone map (MagliasinaNG releases) stays the finished, tested map.

- {ZONES} zones, {SIZE} to download, about the same again free on the disk. In the launcher you can also take single towns.
- Built from branch `ticino` ({SHA}), {DATE}. BeamNG.drive 0.41.
- Install: the **MagliasinaNG launcher** (Ticino tab), or `installer_ticino.zip` -> `Install Ticino.bat`.
  Start the game with the "Start Ticino" shortcut (it starts the streaming helper too).
- Never install it beside the old `ticino_region_*.zip` packs.

## New in this build

- **The roads corrected in all 87 zones**: motorways, bridges, slip roads, tunnels and underpasses drawn again. Fewer walls, pillars and houses stand in the
  lanes, the steps between bridges and roads are gone (Bellinzona Nord, Capolago, Balerna), so are the asphalt wedges at Chiasso and the white gap at
  the Biaschina, and the lake road from Ascona to Ronco is whole. The passages under the station of Lugano are there.
- **Lugano**: the slabs and walls in the lane at the lake front before the LAC and at the crossing of Paradiso are gone, and the car park under
  the Palazzo dei Congressi is open: no wall across the lane any more (its exit ramp has not been driven in the test).
- **A new map on M**, with the hill climbs and rally stages on it: click a race or press "Go" and the car stands at its start.
- **No more freezes of a fifth of a second on long fast drives**: the trees left behind were never removed, and after about 18 km on the motorway each new group of
  trees cost 0.2 s, up to four times in a second. In the test 27 km at 230 km/h went without a frame over a tenth of a second.
- **A smaller download**: about a third less, with the same detail.
- **Lighter by itself on small graphics cards**: below 9.5 GB of video memory the level picks the preset `light`, below 6.5 GB `compact` (real houses to
  ~0.8 km, plain ones beyond). Jerks with blurred textures mean that the video memory is full: lower the texture quality in the game's options too.
  Your own choice in `settings/ticino.json` (`"preset": "standard"`) stands.
- After a jump into a town the real houses load first: ten seconds later no plain wall of the far view stood in front of them any more in the places tested.
- More than thirty places made by hand, 12 hill climbs and 9 rally stages, as in the last version.

## Known limitations

- Two short galleries in canton Uri still miss a few metres of floor at the edge (Steglauitunnel, Brüggwaldbodengalerie).
- Side roads: steps of 0.3 to 1 m at a few places (San Bernardino village, Mergoscia, two side roads of Lugano, a half lane at Chiasso).
- Some smaller tunnels and underpasses have a wall or a pillar that stands a little into the carriageway: slow down there.
- A little grass grows through the road at the north end of the San Bernardino tunnel, and a green band shows over some tunnel mouths.
- No AI traffic and no AI driver (the AI map of all Ticino is switched off for now).
- Short stutters are left while driving (30-60 ms) when new objects and their collision load.
- Chiasso: a round building has no lower walls.
- One internal lane of the shopping centre in Grancia is closed by the building.
- In the other towns too the last buildings appear a little after you arrive. After a jump to a far place parts of the hills behind it
  can be missing for up to half a minute.
- Some spawn points stand in awkward places.
- The game takes longer to start with all the zones in mods (it mounts every zip).

Map data © swisstopo, © OpenStreetMap contributors, official cadastral survey (geodienste.ch), buildings register BFS.
Licence CC BY-NC 4.0.
