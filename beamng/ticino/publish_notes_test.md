# Ticino nightly: NOT TESTED IN THE GAME YET

**The next version of the Ticino, straight from the build.** Nobody has driven it so far. If you want the version that was tested, stay on the stable
one ([`ticino-nightly`](https://github.com/wintrymichi/magliasinaNG/releases/tag/ticino-nightly)).

- {ZONES} zones, {SIZE} to download, about the same again free on the disk.
- Built from branch `ticino` ({SHA}), {DATE}. BeamNG.drive 0.41.
- Install: the **MagliasinaNG launcher** (Ticino tab, nightly), or `installer_ticino.zip` -> `Install Ticino.bat`. Its files take the place of the stable
  ones: both cannot be installed at once.

## New in this build

Everything of the public version 5, and:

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
- The known limitations of the stable version hold here too, but for the missing traffic.

Map data © swisstopo, © OpenStreetMap contributors, official cadastral survey (geodienste.ch), buildings register BFS.
Licence CC BY-NC 4.0.
