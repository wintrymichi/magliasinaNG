**MagliasinaNG v3.2** for BeamNG.drive 0.41. **Two zips, both go in the mods folder:** `magliaso_pura_v3.2.zip` (the map) and `magliaso_pura_v3.2_skin.zip` (the cut slopes, in a zip of its own because GitHub takes at most 2 GB per file). First disable or remove every other `magliaso_pura_*.zip` (v3.1.2, nightlies, test zips: it is the same level), and delete `temp/levels/magliaso_pura/` in the game's user folder. After a game update BeamNG switches every mod off: enable both in the mod manager.

The performance release: the map loads in about 2 minutes instead of 10, with less RAM and video memory, and nothing visible lost. On top of that, the things michi and the street photos asked for: grass right up to the asphalt in the villages too, speed cameras with Swiss fines, stone walls in the grey gneiss of the real ones, the Magliasina bridges and the shops of Magliaso rebuilt from photos.

## Measured in the game (17 December 2026)
BeamNG.drive 0.41.0, Windows 11, Direct3D 12, RTX 4070 12 GB, 31 GB of RAM, Normal preset, empty cache (first load).
- **Load time:** 135 s with an empty cache, 132 s at the second start (v3.1.2 on the same PC and settings: 611 s). The shapes no longer need converting.
- **RAM:** working set 20.7 GB at the peak, 27.8 GB committed (v3.1.2: 31.1 GB committed). 32 GB of RAM is recommended; with 16 GB keep a large page file and close other programs.
- **Video memory:** 7.2 GB at the peak (v3.1.2: 8.3 GB).
- **FPS** (no limit, mean / 1 % low): Magliaso village 112.6 / 83.5, Magliaso roundabout 123.1 / 86.6, Pura hairpin 109.3 / 91.7, Pura 129.5 / 97.5; mean 118.6.
- **Errors:** none from the level in `beamng.log` (no missing material, no file that failed to load).

## What is new
- **Faster and lighter** ([#31](https://github.com/wintrymichi/magliasinaNG/issues/31)):
  - the shapes ship precompiled (`.cdae`): the game no longer converts 10 GB of Collada at the first start (load about 2 minutes instead of 10);
  - a coarser collision mesh for the cut slopes (21.0 -> 12.5 M triangles), no collision on decoration (window and roof relief);
  - the road-edge grass in clumps of four tufts, lighter meadow grass;
  - 14,756 street objects (pallets, bins, lamp bodies, poles, benches, shelters) drawn as forest items instead of single objects;
  - the roof relief culled at 600 m.
- **Grass up to the asphalt in the villages too:** the tufts stopped 3 m short of every garden wall and kerb (only a third of the edges through Magliaso had grass); now they keep 15 cm off the walls (3.3 M tufts).
- **Speed cameras** at 8 places where the cantonal police check most often: a flash and a pop-up with the photo of your car and the Swiss fine for your speed.
- **Stone walls** in coursed grey gneiss, read from photos of the real walls, instead of the pale limestone; grey caps, board-formed concrete.
- **The Magliasina bridges by Da Renato** rebuilt from the street photos: the riveted iron lattice truss of the old bridge on granite pillars, the Cantonale deck with bar railings and raised pavements, the stone channel between them.
- **Magliaso from the photos:** Ristorante Da Renato, McDonald's, Denner and Coop Pronto modelled by hand.
- **From the street photos:** 132 yellow hiking signposts, 77 lamps along the main roads between Ponte Tresa and Agno, far fewer pallets, drums and rubbish bags by the roads.

## Known issues
- **AI traffic is still broken** ([#83](https://github.com/wintrymichi/magliasinaNG/issues/83)): drive without traffic.
- The first load still converts the textures; later loads are faster.
- Via Golf underpass: the footways under the rail deck still stand above the road.

## Screenshots (in the game, BeamNG.drive 0.41)
![The Cantonale at Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-driver-cantonale-magliaso.jpg)
![Grass up to the asphalt on the Cantonale](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-driver-cantonale-grass.jpg)
![The lattice truss of the old Magliasina bridge](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-magliaso-bridge-truss.jpg)
![The Cantonale bridge with its raised pavement](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-magliaso-bridge-pavement.jpg)
![The Magliasina under the bridges](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-magliaso-bridge-river.jpg)
![Ristorante Da Renato](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-da-renato.jpg)
![The front of Da Renato](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-da-renato-sign.jpg)
![The shops of Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-shops-magliaso.jpg)
![Meadow and shops at Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-shops-magliaso-meadow.jpg)
![The shops from the air](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-shops-aerial.jpg)
![A gneiss wall below Pura](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-walls-pura.jpg)
![A gneiss wall at the hairpin](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-walls-hairpin.jpg)
![A hiking signpost](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-signpost.jpg)
![Lamps along the Cantonale](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-lamps-cantonale.jpg)
![Caslano and the lake from the air](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.2/v32-aerial-caslano.jpg)
