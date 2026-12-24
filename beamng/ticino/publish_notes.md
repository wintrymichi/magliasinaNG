# Ticino nightly (experimental)

**All of Canton Ticino as one streamed BeamNG.drive level**, from Chiasso to the Gotthard, rebuilt with the detail of the
Malcantone map. The complete map was tested in the game for a short time (2026-12-24: the four main towns, the Gotthard road
tunnel, Mesocco, Andermatt, Oberwald): no crash, 70 to 91 fps in Ultra on an RTX 4070. Most of the other places have not been
seen in the game yet, so expect missing pieces and bugs. The Malcantone map (MagliasinaNG releases) stays the finished, tested map.

- {ZONES} zones, {SIZE} to download, about the same again free on the disk. In the launcher you can also take single towns.
- Built from branch `ticino` ({SHA}), {DATE}. BeamNG.drive 0.41.
- Install: the **MagliasinaNG launcher** (Ticino tab), or `installer_ticino.zip` -> `Install Ticino.bat`.
  Start the game with the "Start Ticino" shortcut (it starts the streaming helper too).
- Never install it beside the old `ticino_region_*.zip` packs.

## New in this build

- Every zone built again: buildings, shops and petrol stations with invented names, signs, traffic lights, walls and roads as in the
  Malcantone map v3.5; Lugano's centre and the main railway stations by hand.
- The border zones have the houses and roads of Graubünden, Uri and Valais.
- The Gotthard road tunnel and the Ceneri base tunnel now have their middle part, which was missing.
- Far fewer stutters: in the four main towns no frame over 100 ms on our test flight (RTX 4070), 78 to 93 fps.

## Known limitations

- **Gotthard road tunnel**: about 1 km of its 17 km has no solid road, in short stretches and mostly on the Uri side: the car falls
  through. The road also has a hump of almost 3 m near the north exit. Other deep tunnels can have such stretches too. The
  fix is ready and comes with the next update.
- Oberwald has rows of trees hanging in the air on the slopes, and Andermatt has no mountains on the horizon.
- After you arrive in Lugano the town can take more than 20 seconds to appear.
- No AI traffic and no AI driver (the AI map of all Ticino is switched off for now).
- Short stutters are left while driving (30-60 ms) when new objects and their collision load.
- In the other towns too the last buildings appear a little after you arrive.
- Some road edges, banks and walls still show steps or hard texture lines: an update with better ones is in the works.
- Some spawn points stand in awkward places.
- The game takes longer to start with all the zones in mods (it mounts every zip).

Map data © swisstopo, © OpenStreetMap contributors, official cadastral survey (geodienste.ch), buildings register BFS.
Licence CC BY-NC 4.0.
