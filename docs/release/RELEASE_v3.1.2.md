**MagliasinaNG v3.1.2** for BeamNG.drive 0.40. First disable or remove any other `magliaso_pura_*.zip` in the mods folder (it is the same level), and delete `temp/levels/magliaso_pura/` in the game's user folder so the game does not keep shapes it converted for an older zip. After a game update BeamNG switches every mod off: enable this one in the mod manager.

A summer map with much more detail at road level: green flowering meadows and grass right up to the asphalt, a sunny sky, worn and patched asphalt, more detailed buildings and far levels for every mesh. Same zip as the last nightly (sha256 `5b1bb742…f69004bd2`, 2.11 GB, 11.7 GB unpacked).

## Measured in the game (12-13 December 2026)
BeamNG.drive 0.40.6, Windows 11, Direct3D 12, RTX 4070 12 GB, 31 GB of RAM, 2560x1369 window. Measured on the test zips of this version (meadows, sky, asphalt, far levels and road-edge grass), before the building details and the wall feet were added; the final zip was not loaded in the game as a whole.
- **Load time:** about 10 minutes the first time (596 s with an empty cache: the game converts the level's textures and shapes once), about 2 minutes after that (123 s with a warm cache).
- **RAM:** working set 18.7 GB at the peak of the load, 12.7-18.3 GB while driving; the game commits up to 28.8 GB. 32 GB of RAM is recommended; with 16 GB keep a large page file and close other programs.
- **Video memory:** 7.7 GB for the game at its peak, 9.1 GB on the whole GPU (of 12 GB).
- **FPS** (no limit, six fixed places): 59.5 to 76.9. The far levels and the collision mesh of the cut slopes gave +9 to +12 fps at the same places; the grass at the road edge costs 2-5 %.
- The physics load of the static collision went from 76 s to 43 s (49.8 M instead of 55.8 M collision triangles).

## What is new
- **Summer by default:** green flowering meadows, a sunny summer sky and light. The October look of v3.1.1 is kept as a preset of the build (`MAGLIASO_SEASON=autumn`).
- **Grass up to the asphalt:** the bare light strip of gravel along every road is gone; 1.9 million tufts of the meadow's own grass in three rows run to the edge of the carriageway, never on it. The grass texture near the road is finer and calmer.
- **Gardens are lawns:** meadow grass in the gardens round the houses, and no pale paved patches on lawns (16.6 ha of bare asphalt ground turned to grass).
- **Asphalt:** blotches, repairs and more cracks (a stretch every 90 m), also on the big yards; the road overlays no longer flicker.
- **Buildings with relief:** 3D window frames, sills and shutters, parapets and roof units on the flat roofs, glass and roller-shutter doors on the terraces, clad posts and beams under the canopies; the black "footbridge" at Pura (a shop sign band across staggered facades) is gone.
- **Far levels for every mesh** with cull distances (more fps), and a simpler collision mesh for the cut slopes (faster load of the physics).
- **Cut slopes:** no teeth out of the asphalt along diagonal roads, darker earth in the ground's own colour, no light grey strip at their foot.
- **Wall feet:** no saw of terrain teeth along the feet of the walls.

## Known issues
- **AI traffic is still broken** ([#83](https://github.com/wintrymichi/magliasinaNG/issues/83)): drive without traffic. A single AI car in "span" mode from the Magliaso spawn turned into a narrow alley and rolled over.
- The minimap was empty in the test (cause not looked at yet).
- The first load after installing takes about 10 minutes.
- Via Golf underpass: the footways under the rail deck still stand above the road.
- The game warns that its bindless material slots are full (8,192) and refuses one small texture of the island bollards (not a power of 2).

## Screenshots (in the game, BeamNG.drive 0.40.6)
![The Malcantone from the air over Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.1.2/v312-magliaso-aerial.jpg)
![Grass up to the road near Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.1.2/v312-driver-meadow-magliaso.jpg)
![Flowers at the road edge](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.1.2/v312-verge-flowers.jpg)
![A road through a high meadow](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.1.2/v312-driver-meadow-high.jpg)
![The road edge at Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.1.2/v312-driver-verge-magliaso.jpg)
![The Tresa plain](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.1.2/v312-driver-tresa-plain.jpg)
![A meadow road in the west](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.1.2/v312-driver-meadow-west.jpg)
![A wall and a meadow](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.1.2/v312-driver-meadow-southwest.jpg)
![The Malcantone from the air over Pura](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.1.2/v312-pura-aerial.jpg)

## The buildings (cloud renders, before above and after below; not in the game yet)
![Frames, sills and shutters](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/v3.1.2/render/cornici_davanzali_prima_dopo.jpg)
![Flat roofs with parapets](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/v3.1.2/render/tetti_piani_parapetti_prima_dopo.jpg)
![Terrace doors](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/v3.1.2/render/terrazze_porte_finestre.jpg)
![No black footbridge at Pura](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/v3.1.2/render/passerella_nera_prima_dopo.jpg)
