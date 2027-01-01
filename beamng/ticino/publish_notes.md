# Ticino nightly (experimental)

**All of Canton Ticino as one streamed BeamNG.drive level**, from Chiasso to the Gotthard, rebuilt with the detail of the
Malcantone map. This version is the nightly of 1 January 2027, file for file. It comes straight from the build and **we have not tested it in the game as a
whole**: expect missing pieces and bugs. The Malcantone map (MagliasinaNG releases) stays the finished map.

- {ZONES} zones, {SIZE} to download, about the same again free on the disk. In the launcher you can also take single towns.
- Built from branch `ticino` (5e377cb), 2027-01-01. BeamNG.drive 0.41.
- Install: the **MagliasinaNG launcher** (Ticino tab), or `installer_ticino.zip` -> `Install Ticino.bat`.
  Start the game with the "Start Ticino" shortcut (it starts the streaming helper too).
- Never install it beside the old `ticino_region_*.zip` packs.

## New in this version (6)

- **Squares** in the towns and villages are paved with stone slabs, porphyry or cobbles, with benches, fountains, lamps, tables and plants in pots.
- **Signs and posters with invented names**: shops, petrol stations, billboards. No real brand should be left.
- **Stone kerbs** and cleaner pavements; stray patches and lines of road paint are gone.
- **New looks for the houses** everywhere, now also with brick and panel fronts: plaster, stone and roof tiles from photos, calmer colours, windows, chimneys, dormers, canopies and corner stones. Hand-made buildings stay as
  they were.
- **Clean ground**: earth and grass no longer lie over roads, tracks and roofs, the teeth of ground before tall walls and the lone spikes are gone, and buried railway tubes no longer push up a hill.
- **Road lines from the aerial photo**, in the whole canton: centre and edge lines, arrows, stop lines, give-way teeth and hatched areas now lie where the 10 cm photo of swisstopo
  shows them. Where the photo cannot see the road (under trees and bridges, in tunnels) the old lines stay.
- **Lugano built again**: the parapet of the bridge at the Cassarate, the pit at Piazza Manzoni, the tube in the street at the station, the ramp of the underpass, the humps in Via San
  Gottardo and other places that players and we had found. The same rules mended bridges beside a lower road round Chiasso.
- **Via Zurigo in Lugano** made by hand: 82 houses, the things along the street and the tunnel under the station.
- **AI traffic is back.** Choose traffic when you start the level, or later from the radial menu. The cars know the roads round you, and the map follows as you drive. A car that is stuck
  or lost is put back on the road elsewhere.
  With the automatic number there are now 12 to 20 cars instead of the game's 7 to 10 (more processor cores, more cars); below 40 fps they go one at a time.
- **Multiplayer over BeamMP**, for those who run a server: the others' cars stay on the road where your game has no ground yet, their dents show, the map on M shows the players, and
  time trials work in a session. The Ticino needs a BeamMP server of its own; players start the game with `Start Ticino Online.bat`.
  How to: [the guide](https://github.com/wintrymichi/magliasinaNG/blob/ticino/beamng/ticino/beammp/README.md). Without BeamMP nothing changes for you.

Traffic and multiplayer follow [BeamNG.Earth](https://github.com/TecnaGamer/BeamNG.Earth) by TecnaGamer (MIT licence).

## New in version 5

- **Lugano, Paradiso**: the bridge of the ramp towards the motorway no longer hangs over the lane beside it, and has its parapet.
- **Lugano, Piazza Indipendenza**: the low wall that ran into the crossing is gone, and so are two thinner ends of walls in other lanes.
- **Lugano, lights of Paradiso**: the pit between the road and the paving over the closed ramp is closed.
- **Five side roads** that began with a ledge where they leave a bridge now begin with a ramp.

Thanks to supervince07 for the pictures of the three places in Lugano.

## New in version 4

- **The start is on the lake front of Lugano**, and the places made by hand are easy to find: 38 sights are starts of their own (first in the spawn list, with a
  picture), and the map on M marks them; one click takes the car there. (If you once chose a start yourself, the game keeps yours.)
- **Go anywhere**: click any place on the map (M) and a button takes the car to the nearest road.
- **A drive for the first evening**: Lugano to Morcote past seven sights, 13 km, about 18 minutes, no clock. Start it from the map; follow the green line on the minimap.
- **Trees**: one kind of tree everywhere. The simple far trees are now the game's own models, which thin out by themselves with the distance.
- **The five time trials of the Malcantone** are here too, the very same ones, with the same leaderboards. They come on top of the 21 of the Ticino.
- **Locarno**: 30 houses round the station (Muralto) made by hand.
- **Junctions of dirt roads**: where they meet a paved road the asphalt goes through.
- **Trees that stood in houses** are gone, and so are roofs that came up through the deck of a bridge.
- **The A2**: at Chiasso it is as wide as the real one, with its exit lane; between Capolago and Maroggia the two carriageways lie at their real heights. The hole at the
  FoxTown roundabout in Mendrisio is closed.

## Known limitations

- Two short galleries in canton Uri still miss a few metres of floor at the edge (Steglauitunnel, Brüggwaldbodengalerie).
- Side roads: steps of 0.3 to 1 m at a few places (San Bernardino village, Mergoscia, two side roads of Lugano, a half lane at Chiasso).
- Some smaller tunnels and underpasses have a wall or a pillar that stands a little into the carriageway: slow down there.
- A little grass grows through the road at the north end of the San Bernardino tunnel, and a green band shows over some tunnel mouths.
- The multiplayer has not run in the game yet, only in tests outside it. To switch the traffic off for good: `"traffic": false` in
  `settings/ticino.json` in the game's user folder.
- Short stutters are left while driving (30-60 ms) when new objects and their collision load.
- Four thin posts stand across the driveway of the Ospedale Civico in Lugano.
- In the centre of Lugano, with traffic, an RTX 4070 made 65 to 69 frames a second on average; the other places have not been measured. There is a lot to draw at the start in
  Lugano and in Locarno: on a weaker PC take a village as the start.
- Two small places in Lugano got worse: the mouth of a side lane on the Brè side is 0.8 m under the road, and a road edge above Pregassona has a dent of 2 x 2 m.
- In one zone in the mountains of the far north the ground is still the old one. On the A2 bridge at Mendrisio the dashes are missing for about 100 m.
- One internal lane of the shopping centre in Grancia is closed by the building.
- In the other towns too the last buildings appear a little after you arrive. After a jump to a far place parts of the hills behind it
  can be missing for up to half a minute.
- Some spawn points stand in awkward places.
- The game takes longer to start with all the zones in mods (it mounts every zip).

Map data © swisstopo, © OpenStreetMap contributors, official cadastral survey (geodienste.ch), buildings register BFS.
Licence CC BY-NC 4.0.
