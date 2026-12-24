**MagliasinaNG v3.6** for BeamNG.drive 0.41: **one ground, smoother roads.** **One zip now:** `magliaso_pura_v3.6.zip` goes in the mods folder, and there is no `_skin.zip` any more. First disable or remove every other `magliaso_pura_*.zip` (v3.5 and its `_skin.zip`, nightlies, test zips such as `zz_mng_*`: it is the same level), and **clear the game's cache once** (delete `temp/levels/magliaso_pura/` in the game's user folder, or in the launcher *Support Tools*, *Clear Cache*). After a game update BeamNG switches every mod off: enable it in the mod manager. With the [launcher](https://github.com/wintrymichi/magliasinaNG/releases/download/launcher/MagliasinaNG.exe) choose *Stable* and press *Update*: it takes the old zips away and downloads only the parts that changed. The official BeamMP server `server.wintrymichi.ch:30814` moves to v3.6 by itself when nobody is on it.

v3.6 repairs the ground and the roads of the whole map: the slopes are part of the terrain now, the asphalt is much smoother, and the painted lines and guard rails are laid again.

## In brief
- **One ground:** the slopes beside the roads are part of the terrain now. No more pale patches, black strips, holes and stretched rock.
- **Smoother asphalt:** the triangles in the road after Pura and in many other places are gone, and 7,000 notches in the edge of the asphalt are filled.
- **Road lines and guard rails** laid again: 154 km of lines as smooth curves, and rails that follow the road in one line.
- **New time trial:** the Malcantone stage of the Rally del Ticino, Novaggio - Breno - Aranno, 12 km.
- **New bus:** the yellow *PastaAuto* of the Ticino valleys, with a livery by rayselmoni.
- **Lighter:** one zip of 1.9 GB instead of two (2.6 GB), 66.6 fps on average instead of 60.3 on the same flight, 81 s to load instead of 95.

## Measured in the game
24 December 2026, the same PC (BeamNG.drive 0.41, Ryzen 7 7800X3D, 32 GB, RTX 4070), 2560x1440, Ultra settings with DLSS, no frame rate cap, the same flight from Manno over Agno to Magliaso:

| | v3.5 | **v3.6** |
|---|---|---|
| Average frame rate | 60.3 fps | **66.6 fps** |
| Frames over 20 / 33 / 50 ms | 563 / 5 / 1 | **173 / 2 / 0** |
| Loading time, empty cache | 95 s | **81 s** |
| RAM in use, peak | 15.8 GB | **15.6 GB** |
| Video memory, peak | 10.1 GB | **9.8 GB** |

Measured with the test build of the same afternoon. The zip of this release adds the last repair of the steps in the road surface; it was loaded, driven and photographed once more after that. v3.6 was not measured on Low settings: expect about the figures of [v3.5](https://github.com/wintrymichi/magliasinaNG/blob/main/docs/release/RELEASE_v3.5.md), 11.2 GB of RAM and 4.8 GB of video memory.

## What is new
**One ground instead of two**
- Up to v3.5 the slopes beside the roads were a second ground laid over the terrain. Where the two did not meet there were pale patches, black strips, holes and stretched rock. Now there is only the terrain, over the whole map, shaped to the roads, walls, yards and houses.
- The steepest banks have a new mossy ground, drawn after the game's, that is no longer stretched. The meadows beside the woods are no longer black.
- The black slits under the rock cuts, a known issue of v3.5, are gone with the second ground.

**Roads**
- The triangles in the asphalt after Pura are gone, and most of those elsewhere: single points out of the road, rows of teeth where two pieces of road with different slopes met, and a hole two metres deep at the left edge of the Cantonale above Pura.
- About 7,000 notches in the edge of the asphalt are filled, and 34 km of upright edge now slope down to the ground. Short notches are left at some wall ends.
- Pavements lie at the height of their road: some stood upright between two roads. 14 walls on the road from Magliaso to Pura have a straight top.
- 154 km of painted lines are laid again as smooth curves. The 30 zones say ZONA 30, as in Ticino.
- The guard rails follow the edge of the road in one line, and their pieces are joined.

**New places and vehicles**
- The Malcantone stage of the Rally del Ticino as a time trial with checkpoints: Novaggio - Breno - Aranno, 12 km.
- The *PastaAuto*, a yellow bus of the Ticino valleys: a configuration of the Wentward DT40L with a Ticino number plate. Livery by rayselmoni.
- The wayside cross of Bedigliora stands at its real junction, where the roads to Curio and Banco meet.

## Known issues
- **Tyres can still burst** at some kerbs and road edges. The repair comes in a later version.
- **AI traffic** ([#83](https://github.com/wintrymichi/magliasinaNG/issues/83)): cars still crash at some junctions and hairpins and the queue behind them stops.
- Some steps and low rows of teeth are left in the asphalt where two pieces of road with different slopes meet (steps over 5 cm in 86 places, most of them beside the road), and some small faults beside the roads. The [list of known problems](https://github.com/wintrymichi/magliasinaNG/blob/main/docs/problemi_noti.md) has examples with their coordinates.

## Screenshots in the game
BeamNG.drive 0.41, 2560x1440, Ultra settings with DLSS, 24 December 2026.

![The yellow bus PastaAuto at Caslano](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-bus-pastaauto.jpg)
![From the driver's seat: the Cantonale after Pura, smooth again](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-driver-after-pura.jpg)
![From the driver's seat: a bend above the Magliaso hairpins](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-driver-bend-pura-road.jpg)
![The wayside cross of Bedigliora at its junction](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-cross-bedigliora.jpg)
![From the driver's seat: the start of the rally stage to Aranno](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-driver-rally-start.jpg)
![From the driver's seat: a road through the woods near Purasca](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-driver-woods-purasca.jpg)
![From the driver's seat: above Magliaso, on the way to Pura](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-driver-above-magliaso.jpg)
![The Cantonale to Pura and its slopes from above](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-cantonale-slopes-aerial.jpg)
![The Cantonale above Pura, a second look at the repaired road](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-driver-cantonale-above-pura.jpg)
![The PastaAuto from the side](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-bus-pastaauto-side.jpg)
![The PastaAuto from behind](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.6/v36-bus-pastaauto-back.jpg)
