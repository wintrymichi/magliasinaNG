# Ticino nightly: HARDLY TESTED IN THE GAME YET

**The next version of the Ticino, straight from the build.** Of the new parts only the centre of Lugano has been driven so far, in a trial. If you want the version that was tested, stay on the stable
one ([`ticino-nightly`](https://github.com/wintrymichi/magliasinaNG/releases/tag/ticino-nightly)).

- {ZONES} zones, {SIZE} to download, about the same again free on the disk.
- Built from branch `ticino` ({SHA}), {DATE}. BeamNG.drive 0.41.
- Install: the **MagliasinaNG launcher** (Ticino tab, nightly), or `installer_ticino.zip` -> `Install Ticino.bat`. Its files take the place of the stable
  ones: both cannot be installed at once.

## New in this build

Everything of the public version 5, and:

- **Squares** in the towns and villages are paved with stone slabs, porphyry or cobbles, with benches, fountains, lamps, tables and plants in pots. New since the nightly of 31 December.
- **Signs and posters with invented names**: shops, petrol stations, billboards. No real brand should be left. New since the nightly of 31 December.
- **Stone kerbs** and cleaner pavements; stray patches and lines of road paint are gone. New since the nightly of 31 December.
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

Both follow [BeamNG.Earth](https://github.com/TecnaGamer/BeamNG.Earth) by TecnaGamer (MIT licence).

## Not known yet

- The multiplayer has not run in the game so far, only in tests outside it; nor has the larger number of cars. How many frames the traffic costs has not been measured.
- To switch the traffic off for good: `"traffic": false` in `settings/ticino.json` in the game's user folder.
- Squares, signs, kerbs, houses, ground, lines and Via Zurigo were checked with measures and renders only.
- Two small places in Lugano got worse: the mouth of a side lane on the Brè side is 0.8 m under the road, and a road edge above Pregassona has a dent of 2 x 2 m.
- The new houses and squares hold more detail. In the centre of Lugano, with traffic, our PC (RTX 4070) still made 65 to 69 frames a second on average; the other places were not measured.
- Coming from the nightly of 31 December nearly every file is new, so the launcher may download the whole map again.
- In one zone in the mountains of the far north the ground is still the old one.
- On the A2 bridge at Mendrisio the dashes are missing for about 100 m.
- The known limitations of the stable version hold here too, but for the missing traffic.

Map data © swisstopo, © OpenStreetMap contributors, official cadastral survey (geodienste.ch), buildings register BFS.
Licence CC BY-NC 4.0.
