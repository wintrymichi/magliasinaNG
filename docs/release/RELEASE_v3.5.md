**MagliasinaNG v3.5** for BeamNG.drive 0.41: **the light version.** **Two zips, both go in the mods folder:** `magliaso_pura_v3.5.zip` (the map) and `magliaso_pura_v3.5_skin.zip` (the cut slopes, in a zip of its own because GitHub takes at most 2 GB per file). First disable or remove every other `magliaso_pura_*.zip` (v3.4, nightlies, test zips such as `zz_mng_*`: it is the same level), and **clear the game's cache once** (delete `temp/levels/magliaso_pura/` in the game's user folder, or in the launcher *Support Tools*, *Clear Cache*): some textures kept their name but changed. After a game update BeamNG switches every mod off: enable both in the mod manager. With the [launcher](https://github.com/wintrymichi/magliasinaNG/releases/download/launcher/MagliasinaNG.exe) choose *Stable* and press *Update*. The official BeamMP server `server.wintrymichi.ch:30814` moves to v3.5 by itself when nobody is on it.

The same map as v3.4, made much lighter: less RAM, less video memory, a shorter loading time and a higher frame rate, so that it also runs on PCs with 16 GB of RAM.

## Measured in the game
22 December 2026, the same PC (BeamNG.drive 0.41, Ryzen 7 7800X3D, 32 GB, RTX 4070) and the same 15-minute drive through six villages, Low settings, 2560x1440, DLAA (Direct3D 12, no frame rate cap):

| | v3.4 | **v3.5** |
|---|---|---|
| Average frame rate | 70 fps | **92 fps** |
| Frame rate in the worst seconds (1% low) | 64 fps | **76 fps** |
| Frames over 50 ms | 51 | **37** (almost all from the test's teleports) |
| RAM in use, peak | 16.3 GB | **11.2 GB** |
| Video memory, peak | 7.9 GB | **4.8 GB** |
| Loading time | 140 s | **91 s** |

On High settings (2560x1440, DLAA, the pictures below) the map ran at 65-106 fps, with 12.6-13.5 GB of RAM and 7.1-7.7 GB of video memory.

## What is new
**Lighter**
- The detailed shapes load in tiles around the car while you drive; far away a simple copy is always there. The pieces near the car are loaded so that they do not stop the game (no stutter while driving).
- In a time trial only the surroundings of the race road load in detail.
- Far buildings and roads are drawn with one small blurred texture. They stay visible and are lit at night.
- Simpler collision shapes, for a shorter loading time.
- Gone: walls inside the roads, faces buried in walls and ground, duplicates, and the empty parts of the texture sheets (almost half of all texture pixels, for the video memory).

**Better**
- Every spawn point has its own picture and a readable name.
- The edge of the asphalt slopes down to the ground instead of a sharp step (fewer punctures on the Magliaso - Pura hairpins).
- Rock faces on the cut rock, and bushes instead of the oversized cypress hedges.

**If something looks wrong:** open the console (GE Lua) and type `dump(magliaso_stream.status())`. To compare without the loading in tiles: `magliaso_stream.setEnabled(false)`, and `magliaso_stream.setEnabled(true)` to turn it on again.

## Known issues
- **Black slits under some rock cuts** along the roads (for example on the climb to Pura): the ground under the edge of the rock is too low. It was there in v3.4 too; the fix comes in v3.6.
- **AI traffic** ([#83](https://github.com/wintrymichi/magliasinaNG/issues/83)): cars still crash at some junctions and hairpins and the queue behind them stops.
- The car parks still have the old parking spots.

## Screenshots in the game
BeamNG.drive 0.41, High settings, 2560x1440, DLAA, 22 December 2026 (frame rate measured at each place over 8 seconds of driving).

![The Cantonale at Magliaso (83 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-magliaso-cantonale.jpg)
![Magliaso by Da Renato (79 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-magliaso-da-renato.jpg)
![The square of Caslano (89 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-caslano-piazza.jpg)
![Ponte Tresa by the lake (106 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-ponte-tresa-lago.jpg)
![Pura (82 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-pura-paese.jpg)
![The hairpins below Pura (67 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-tornanti-pura.jpg)
![The centre of Agno (76 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-agno-centro.jpg)
![Novaggio (83 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-novaggio.jpg)
![The road over Arosio (72 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-passo-arosio.jpg)
![The Alto Malcantone from above (65 fps)](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.5/v35-alto-malcantone.jpg)
