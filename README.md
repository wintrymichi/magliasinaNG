<div align="center"> 

# Ticino · BeamNG.drive

**The whole of Canton Ticino (Switzerland) rebuilt at 1:1 scale for BeamNG.drive: 2,812 km² in a single map, from Chiasso to the Gotthard, with Lugano, Bellinzona, Locarno, Mendrisio and the valleys.**

![BeamNG.drive 0.41](https://img.shields.io/badge/BeamNG.drive-0.41-orange)
![Ticino](https://img.shields.io/badge/Ticino-experimental-blue)
![Malcantone](https://img.shields.io/badge/Malcantone-3.6.3%20stable-blue)
![Scale](https://img.shields.io/badge/scale-1%3A1-brightgreen)
![Area](https://img.shields.io/badge/area-2%2C812%20km%C2%B2-informational)
![Data](https://img.shields.io/badge/data-swisstopo%20%C2%B7%20MU%20TI%20%C2%B7%20OSM-lightgrey)
[![License](https://img.shields.io/badge/license-CC%20BY--NC%204.0-lightgrey)](LICENSE)
[![Website](https://img.shields.io/badge/website-wintrymichi.ch-00549b)](https://wintrymichi.ch)

**[wintrymichi.ch](https://wintrymichi.ch)** · [Download the launcher (Windows)](https://github.com/wintrymichi/magliasinaNG/releases/download/launcher/MagliasinaNG.exe) · [Ticino: notes and files](https://github.com/wintrymichi/magliasinaNG/releases/tag/ticino-nightly) · [Malcantone v3.6.3](https://github.com/wintrymichi/magliasinaNG/releases/latest) · [Community Discord](https://discord.gg/hsNutadgVh)

[![Donate with PayPal](https://img.shields.io/badge/Donate-PayPal-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/wintrymichii)

![Lugano and its lake, in the game](beamng/verifica/screenshots/ticino/ticino-lugano-lake.jpg)

</div>

This mod turns the canton in the south of Switzerland into a drivable BeamNG.drive map: its roads, motorways and tunnels, its buildings, woods and lakes, at their real position and height. The ground, the towns and the woods load around the car while you drive.

A Python pipeline builds it from open data: swisstopo (terrain, roads, buildings, aerial photos), the official cadastral survey, the Federal Register of Buildings and OpenStreetMap. About fifty of the best-known places were then modelled one by one, from castles to stations; the shop and company names on them are parodies. Street-level photos are used only as a **visual reference**: none is in the repository or in the map ([how the map is made](docs/how_the_map_is_made.md)).

**There are two maps**, and on Windows you can keep both installed:

| | **Ticino** | **Malcantone** |
|---|---|---|
| **What it is** | the whole canton in one map | the hills west of Lugano, where the project began |
| **Area** | 2,812 km² | 58.6 km² |
| **State** | **experimental**: expect missing pieces and bugs | **finished and stable**, v3.6.3 |
| **Download** | about 27 GB, or only the towns you choose | 1.9 GB |
| **Runs on** | Windows | Windows, and a Mac through BeamMac (not tested yet) |
| **AI traffic** | not yet | yes, still being improved |
| **Multiplayer** | not yet | [official BeamMP server](#multiplayer-beammp) |
| **Read more** | [The Ticino map](#the-ticino-map) | [The Malcantone map](#the-malcantone-map) |

On a Mac or a less powerful PC, take the Malcantone.

**Contents:** [Screenshots](#screenshots) · [Install](#install) · [The Ticino map](#the-ticino-map) · [The Malcantone map](#the-malcantone-map) · [New in v3.6](#new-in-v36) · [Multiplayer (BeamMP)](#multiplayer-beammp) · [Requirements](#requirements) · [Where to drive](#where-to-drive) · [Troubleshooting](#troubleshooting) · [Known limitations](#known-limitations) · [Community showcase](#community-showcase) · [Credits](#credits) · [Licence](#licence) · [More documentation](#more-documentation)

## Screenshots

Ticino, taken in the game. More of both maps are in the [gallery](docs/gallery.md).

| | |
|---|---|
| ![Madonna del Sasso](beamng/verifica/screenshots/ticino/ticino-madonna-del-sasso.jpg)<br>*Madonna del Sasso, above Locarno* | ![Castelgrande](beamng/verifica/screenshots/ticino/ticino-bellinzona-castelgrande.jpg)<br>*Castelgrande, Bellinzona* |
| ![Ponte dei Salti](beamng/verifica/screenshots/ticino/ticino-ponte-dei-salti.jpg)<br>*Ponte dei Salti, Lavertezzo* | ![The Gotthard pass](beamng/verifica/screenshots/ticino/ticino-gottardo.jpg)<br>*The Gotthard pass* |
| ![Gandria](beamng/verifica/screenshots/ticino/ticino-gandria.jpg)<br>*The lake road at Gandria* | ![Mendrisio](beamng/verifica/screenshots/ticino/ticino-mendrisio-alto.jpg)<br>*Mendrisio from above* |
| ![Locarno](beamng/verifica/screenshots/ticino/ticino-locarno-lago.jpg)<br>*Locarno and Lake Maggiore* | ![The LAC](beamng/verifica/screenshots/ticino/ticino-lugano-lac.jpg)<br>*The lake front and the LAC, Lugano* |

## Install

### With the launcher (Windows, recommended)

1. **Download [MagliasinaNG.exe](https://github.com/wintrymichi/magliasinaNG/releases/download/launcher/MagliasinaNG.exe)** and open it. Nothing to install; if Windows warns about an unknown app, choose *More info*, then *Run anyway*.
2. **For Ticino**, open the *Ticino* tab (the first one), choose the whole canton or only some towns, and start the download. When it is done, press *Play* in the same tab: Ticino has to be started from there, not from the game alone.
3. **For the Malcantone**, open the *Malcantone* tab and press *Install*, then *Play* (the more experimental *Nightly* is turned on in Settings). The launcher puts the map in the game's `mods` folder, removes its older versions and switches the new one on.
4. **To update**, open the launcher again: it shows what is new, downloads only what changed when it can, and updates itself.

The launcher's code is in [beamng/launcher](beamng/launcher) and its builds are in the [launcher release](https://github.com/wintrymichi/magliasinaNG/releases/tag/launcher).

### Ticino without the launcher (Windows)

Download `installer_ticino.zip` from the [Ticino release](https://github.com/wintrymichi/magliasinaNG/releases/tag/ticino-nightly), unpack it, close the game and open `Install Ticino.bat`. It downloads and checks all the files. Then start the game with the *Start Ticino* shortcut on the desktop.

### Malcantone: manual install

1. **Download** `magliaso_pura_v3.6.3.zip` from the [latest release](https://github.com/wintrymichi/magliasinaNG/releases/latest). Since v3.6 the map is one zip again: there is no `_skin.zip` any more.
2. **Install it:** copy the zip, without unpacking it, to `Documents/BeamNG.drive/current/mods/` (or add it from the game's mod manager).
3. **Remove older versions** of the map from the same folder (any other `magliaso_pura_v*.zip`, the `_skin.zip` of v3.2 to v3.5 too, and any nightly or test zip). Every version uses the same level name, `magliaso_pura`, so two zips in the folder conflict.
4. **Enable it** in the game's mod manager if it shows as disabled: after an update of the game BeamNG.drive switches every mod off.
5. **Play:** in the game choose *Freeroam* → *Malcantone - Magliaso, Pura and around*. You start at the Magliaso junction, at the foot of the cantonal road to Pura.

### Malcantone: on a Mac (Apple Silicon, not tested yet)

BeamNG.drive has no Mac version. The free app [BeamMac](https://github.com/jx-grxf/BeamMac) (made by another author) runs the Windows game on a Mac, and the Malcantone works in it like any other mod (Ticino does not run on a Mac). The Windows launcher does not run on a Mac: a small script does its job.

**What you need:** a Mac with an Apple chip (M1, M2, M3, M4 or newer: click the Apple logo at the top left, then *About This Mac*, and look next to *Chip*), macOS 14 or newer, about 75 GB of free disk, and BeamNG.drive bought on Steam.

1. **Get BeamMac.** Open the [BeamMac download page](https://github.com/jx-grxf/BeamMac/releases/latest) and click the file that ends in `.dmg`.
2. **Install BeamMac.** Open the downloaded file and drag the BeamMac icon onto the *Applications* folder.
3. **Open BeamMac** from *Applications*. If the Mac says it cannot be opened: open *System Settings* → *Privacy & Security*, scroll down and click *Open Anyway*, then open BeamMac again.
4. **Click *Install* in BeamMac** and wait until it is done (it downloads about 265 MB).
5. **Log in to Steam** in the window that opens, then click *Install* next to BeamNG.drive. Wait until the game is downloaded (about 55 GB, this takes a while).
6. **Start the game once** from BeamMac, wait for the main menu, then quit the game.
7. **Open Terminal:** press <kbd>⌘ Command</kbd> + <kbd>Space</kbd>, type `Terminal` and press <kbd>Enter</kbd>. A window with text opens.
8. **Copy this line, paste it into Terminal** (<kbd>⌘ Command</kbd> + <kbd>V</kbd>) **and press <kbd>Enter</kbd>:**
   ```sh
   bash <(curl -fsSL https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/mac/install_mac.sh)
   ```
9. **Type `1` and press <kbd>Enter</kbd>** to install the map. If the script says your Mac has 16 GB of memory or less, type `3` instead (the lighter *Lite* map). Wait until it writes *Done* (it downloads about 1.9 GB). You can close Terminal then.
10. **Play:** start the game from BeamMac, choose *Freeroam* and then *Malcantone - Magliaso, Pura and around*. The first load is slow; the next ones are faster.

To update the map later, do steps 7 to 9 again. To remove it, type `4` at step 9.

Something went wrong? If the script says it did not find the mods folder, do step 6 again. By hand, without the script, the zip goes to `~/Library/Application Support/BeamMac/data/prefix/drive_c/users/<your name>/AppData/Local/BeamNG/BeamNG.drive/current/mods/` (BeamMac's *Mods* page also takes it by drag and drop).

## The Ticino map

**It is an experimental version.** Many places have not been checked in the game yet. What changed last and the full list of known faults are in the [release notes](https://github.com/wintrymichi/magliasinaNG/releases/tag/ticino-nightly); the code is on the branch [`ticino`](https://github.com/wintrymichi/magliasinaNG/tree/ticino/beamng/ticino).

| | |
|---|---|
| **Area** | all 2,812 km² of the canton and a little beyond its border, in 87 zones |
| **Where to start** | 452 spawn points with the names of the real towns and villages |
| **Map (key M)** | the whole canton: search a place or click on it and the car goes there |
| **Races** | 12 hill climbs (Monte Brè, the Tremola, the Alpe di Neggia...) and 10 stages of the Rally del Ticino, started from the map or the launcher |
| **Motorways and tunnels** | the A2 with its service areas, the Gotthard and the San Bernardino tunnels |
| **Modelled one by one** | about fifty places: the castles of Bellinzona, Madonna del Sasso, the lake front of Lugano, Ponte dei Salti, the Verzasca dam, the airport of Agno, Bosco Gurin, the Gotthard pass... |

**What your PC needs:** Windows, BeamNG.drive 0.41, 16 GB of RAM (32 GB recommended), a graphics card with 8 GB of video memory and about 55 GB free on the disk for the whole canton. With less video memory the map picks a lighter setting by itself. The version of 27 December, tested on an RTX 4070 on Ultra settings, loaded in about 20 s and ran at 57 (Locarno) to 86 fps (Chiasso) standing in the town centres. Later versions have not been measured yet.

**What is missing or wrong today:**

- No AI traffic, no online play, no Mac version.
- Short stutters while driving, when new objects load. In the towns the last buildings appear a little after you arrive.
- Steps of 0.3 to 1 m on a few side roads, and walls or pillars that stand a little into the lane in some smaller tunnels and underpasses.
- Patches of earth where some dirt roads meet the asphalt, and some trees inside houses.

## The Malcantone map

The Malcantone is the hilly corner of Ticino west of Lugano, between Lake Lugano and the Italian border: Ponte Tresa, Caslano, Agno, Bioggio, Gravesano, Arosio, Novaggio and the villages between them. It was the first map of this project and is still the finished, tested one. **Everything from here to the known limitations is about the Malcantone.**

| | |
|---|---|
| ![A bend above the Magliaso hairpins](beamng/verifica/screenshots/v3.6/v36-driver-bend-pura-road.jpg)<br>*A bend above the Magliaso hairpins, from the driver's seat* | ![The yellow bus PastaAuto](beamng/verifica/screenshots/v3.6/v36-bus-pastaauto.jpg)<br>*The yellow bus PastaAuto at Caslano* |
| ![The Cantonale after Pura](beamng/verifica/screenshots/v3.6/v36-driver-after-pura.jpg)<br>*The Cantonale after Pura, smooth again* | ![The wayside cross of Bedigliora](beamng/verifica/screenshots/v3.6/v36-cross-bedigliora.jpg)<br>*The wayside cross of Bedigliora* |
| ![The start of the rally stage](beamng/verifica/screenshots/v3.6/v36-driver-rally-start.jpg)<br>*The start of the rally stage to Aranno* | ![Above Magliaso](beamng/verifica/screenshots/v3.6/v36-driver-above-magliaso.jpg)<br>*Above Magliaso, on the way to Pura* |
| ![Woods near Purasca](beamng/verifica/screenshots/v3.6/v36-driver-woods-purasca.jpg)<br>*A road through the woods near Purasca* | ![The Cantonale to Pura from above](beamng/verifica/screenshots/v3.6/v36-cantonale-slopes-aerial.jpg)<br>*The Cantonale to Pura and its slopes from above* |
| ![The Cantonale at Magliaso](beamng/verifica/screenshots/v3.5/v35-magliaso-cantonale.jpg)<br>*The Cantonale at Magliaso (v3.5)* | ![Ponte Tresa by the lake](beamng/verifica/screenshots/v3.5/v35-ponte-tresa-lago.jpg)<br>*Ponte Tresa by the lake (v3.5)* |
| ![The lattice truss](beamng/verifica/screenshots/v3.2/v32-magliaso-bridge-truss.jpg)<br>*The lattice truss of the old Magliasina bridge (v3.2)* | ![Caslano from the air](beamng/verifica/screenshots/v3.1.1/v311-caslano-aerial.jpg)<br>*Caslano and the lake (v3.1.1)* |

*In the game (BeamNG.drive 0.41 and 0.40, RTX 4070), v3.6 where no version is named.*

## New in v3.6

v3.6 repairs the ground and the roads of the whole map ([release notes](docs/release/RELEASE_v3.6.md)):

- **Two police cars (v3.6.3).** The *Polizia cantonale* (ETK 800 wagon) and the *Polizia comunale* (Cherrier Tograc) of Ticino, with blue lights and siren, in the vehicle selector ([release notes](docs/release/RELEASE_v3.6.3.md)). The rest of v3.6.3 is v3.6.2.
- **Billboards off the road (v3.6.2).** Advertising billboards no longer stand on the road, on pavements, in yards or inside houses, and no longer hide junctions: 39 moved, 30 removed ([release notes](docs/release/RELEASE_v3.6.2.md)).
- **Tyres that do not burst (v3.6.1).** Taking a kerb or the edge of the road sideways no longer leaves a tyre flat ([release notes](docs/release/RELEASE_v3.6.1.md)). Rims, suspension and bodywork still break. The rest of v3.6.1 is v3.6.
- **One ground.** The slopes beside the roads were a second ground laid over the terrain; now they are part of it. No more pale patches, black strips, holes and stretched rock.
- **Smoother asphalt.** The triangles in the road after Pura and in many other places are gone, and 7,000 notches in the edge of the asphalt are filled.
- **Road lines, guard rails, pavements, walls.** 154 km of lines laid again as smooth curves, rails that follow the road in one line, pavements at the height of their road, straight tops for 14 walls on the road from Magliaso to Pura.
- **A rally stage** as a time trial, Novaggio - Breno - Aranno (12 km), **a yellow bus**, the *PastaAuto*, and the wayside cross of Bedigliora at its real junction.
- **One zip** of 1.9 GB instead of two. Clear the game's cache once after installing it (delete `temp/levels/magliaso_pura/` in the game's user folder).

Measured on 24 December 2026 on the same PC (BeamNG.drive 0.41, Ryzen 7 7800X3D, 32 GB, RTX 4070, 2560x1440, Ultra settings with DLSS, no frame rate cap), the same flight from Manno over Agno to Magliaso:

| | v3.5 | v3.6 |
|---|---|---|
| Average frame rate | 60.3 fps | **66.6 fps** |
| Frames over 20 / 33 / 50 ms | 563 / 5 / 1 | **173 / 2 / 0** |
| Loading time, empty cache | 95 s | **81 s** |
| RAM in use, peak | 15.8 GB | **15.6 GB** |
| Video memory, peak | 10.1 GB | **9.8 GB** |

On Low settings the map needs much less: see [Requirements](#requirements).

The [nightly](https://github.com/wintrymichi/magliasinaNG/releases/tag/nightly) (*Nightly* in the launcher) is where the next version is tried first: it is a test build, not a release.

## Multiplayer (BeamMP)

There is an official [BeamMP](https://beammp.com) server for the Malcantone: **`server.wintrymichi.ch`**, port **`30814`**. It runs the stable version (now v3.6.3) and updates itself when a new one comes out, only when nobody is on it. Your own car mods are not affected.

**With the launcher (Windows, 1.6 or newer):** open the *Online* tab. It shows whether the server is up, who is on it and which map version it runs against yours (install the stable version if they differ). Press ***Play online***: the launcher downloads [BeamMP](https://beammp.com)'s own launcher when it is missing, gives it the map you already have (no second 1.9 GB download), starts the game and joins the server, in about 2 minutes. The first time, accept BeamMP's terms when it asks.

**By hand:**

1. **Install BeamMP** from [beammp.com](https://beammp.com) (free; it needs BeamNG.drive from Steam) and start its launcher.
2. In the game choose *Multiplayer*, then *Direct Connect*, and enter `server.wintrymichi.ch` and port `30814`.
3. The first time, BeamMP downloads the map from the server (one zip, about 1.9 GB). You do not need to install it in `mods` for this.

Other players see the name of your BeamMP account. Without an account you join as a guest (the launcher does this by itself if you are not logged in) and BeamMP gives you an automatic name: to play with your own name, create a free account on [beammp.com](https://beammp.com) and log in once in the game.

## Requirements

- **BeamNG.drive 0.41** and **16 GB of RAM** (32 GB is comfortable).
- **About 1.9 GB of disk** for the zip of v3.6.3, more for the game's cache of the converted shapes.
- **What to expect:** on Low settings (BeamNG.drive 0.41, RTX 4070, 2560x1440, DLAA, a 15-minute drive with v3.5) 91 s to load, 11.2 GB of RAM in use at the peak, 4.8 GB of video memory, 92 fps on average; on High settings 65-106 fps at ten places, 12.6-13.5 GB of RAM, 7.1-7.7 GB of video memory. v3.6 is a little lighter than v3.5 on the same flight (see [New in v3.6](#new-in-v36)).
- The first load is the slowest, because the game converts the map's shapes and tree pictures and keeps them in its cache.

The requirements and measures of the older versions are in the [CHANGELOG](CHANGELOG.md).

## Where to drive

![Map of the playable area: roads, trails and villages](web/map.svg)

The Malcantone has 30 spawn points. Pick one in the game's spawn menu once the level is loaded.

| Spawn point | Where it puts you |
|---|---|
| `spawn_magliaso` (default) | the Magliaso junction, facing up the cantonal road to Pura |
| `spawn_mid` | halfway up the Magliaso–Pura cantonal road |
| `spawn_pura` | the top of the cantonal road, 160 m from Curio |
| one per village | `spawn_agno`, `spawn_aranno`, `spawn_arosio`, `spawn_astano`, `spawn_banco`, `spawn_bedigliora`, `spawn_bioggio`, `spawn_bosco_luganese`, `spawn_breno`, `spawn_cademario`, `spawn_caslano`, `spawn_cassina_d_agno`, `spawn_castelrotto`, `spawn_cimo`, `spawn_gravesano`, `spawn_magliaso_paese`, `spawn_manno`, `spawn_miglieglia`, `spawn_molinazzo_di_monteggio`, `spawn_monteggio`, `spawn_neggio`, `spawn_novaggio`, `spawn_ponte_tresa`, `spawn_pura_paese`, `spawn_purasca`, `spawn_sessa`, `spawn_vernate` |

A few drives to start with:

- **Magliaso → Pura**, the Strada Cantonale (3.7 km). This is where the project began, and the most detailed road on the map: markings, signs, street lamps and walls placed from the panoramas.
- **Along the lake**, from Magliaso on the Strada Regina to Agno, then through Bioggio and Manno to Gravesano (8.8 km).
- **The Penudria**, the hairpin pass from Gravesano up to Arosio (Stradón da Rós).
- **The Alto Malcantone loop** (new in v2.8): from Arosio over Mugena, Vezio, Fescoggia and Breno down to Miglieglia and Novaggio (9.6 km), then back down to the lake.
- **Caslano and Via Torrazza**, the narrow lakeside road to the Torrazza, and the border bridge at Ponte Tresa. Since v3.0.40 the whole of Caslano is in the map, with the golf course and the whole Monte Caslano, and the whole village of Arosio.
- **Time trials:** five races with checkpoints and the game's leaderboard, started from the big map or at their start on the road: the hillclimbs Magliaso – Pura (3.7 km) and the Penudria Gravesano – Arosio (4.1 km), the hairpins Astano – Banco (3.0 km), the village stage Novaggio – Miglieglia – Breno (5.6 km), each also the other way round, and since v3.6 the Malcantone stage of the Rally del Ticino, Novaggio – Breno – Aranno (12.2 km, also both ways).
- **The Monte Lema cable car** (new in v3.0.40), from Miglieglia up to the radar dome on the summit: to look at from the roads of the Alto Malcantone.
- **Off the asphalt:** every trail, mule track, forest road and stairway in the area has a solid surface. Since v2.4 gravel, dirt, setts and cobblestones also change the grip.

AI traffic works on the whole road network, with one-way streets, roundabouts and dual carriageways. Roads closed to traffic are avoided. Since v3.0.40 it follows the Swiss limits (20 to 80 km/h), stops at the STOP signs, gives way at the give-way lines and keeps one lane each way on two-way roads from 4.5 m. Since v3.3 the AI road network is rebuilt with explicit junctions; the traffic is better but still not finished ([#83](https://github.com/wintrymichi/magliasinaNG/issues/83)): see [Known limitations](#known-limitations).

## At a glance

| | |
|---|---|
| **Area** | about 58.6 km² (since v3.0.40 the whole of Caslano with Monte Caslano and the whole village of Arosio; 56 km² in v2.8 and v3.0, 52 km² up to v2.7), a 12.3 × 12.3 km terrain at 1.5 m (swissALTI3D LiDAR) |
| **Roads and trails** | 228 km of roads and 337 km of trails, mule tracks and stairways, all drivable; 167 bridges; since v2.2 also the pass above Gravesano to Arosio, the Ponte Tresa–Caslano cantonal road and Via Torrazza; since v2.4 asphalt, gravel, dirt, setts and cobblestones according to OpenStreetMap; since v2.7 dirt and gravel tracks flush with the ground |
| **Buildings** | 12,792 buildings (swissBUILDINGS3D and the official survey) with façades, windows, shutters, doors, shop windows, plinths and chimneys |
| **Guardrails** | 2.0 km on the Magliaso–Pura cantonal road and, since v2.2, another 9.7 km on the rest of the network, wherever the panoramas show them |
| **Vegetation** | every tree measured in the surface model: about 161,000 trees and shrubs with the game's models near the roads, and since v2.7 another 201,634 lighter drawn trees on the slopes further away; kept out of the roads' clearance envelope. Since v3.0 every tree takes the model closest to its real height (no shrunk models), and the woods outside the cadastral survey (the Collina d'Oro, the Italian side, the ridges around) are planted from ESA WorldCover: about 330,000 more far trees on 64 km². Grass and flowers with the game's own textures (v2.6), palms in lakeside gardens, vines on their wires in 475 vineyards |
| **Water** | Lake Lugano and, since v2.4, the rivers (Magliasina, Vedeggio, Tresa and the other watercourses surveyed as areas) |
| **Markings** | detected in the 10 cm orthophoto and, since v2.7, redrawn as they are painted in Switzerland: smooth lines, regular dashes, standard yellow pedestrian crossings; in v3.6 154 km of lines laid again as smooth curves |
| **Road signs** | since v2.7 Swiss signs on the whole network (286 new: crossings, roundabouts, one-way streets, zones, speed limits, village limits, signs mapped in OpenStreetMap), plus STOP and give-way signs, bus stops and the cantonal road's plates |
| **AI traffic** | complete network with one-way streets, roundabouts and dual carriageways; since v3.0.40 welded at the junctions (235 of 242 km in one network), Swiss speed limits, STOP and give way, a lane each way from 4.5 m, European cars |
| **Landmarks** (v3.0.40) | the churches, chapels and bell towers with bell chambers and bells, clock faces lit at night, crosses, portals, rose windows and stone quoins; the Monte Lema cable car with its pylons and cabins, the radar dome on the summit |
| **Time trials** | four races with checkpoints and the game's leaderboard, each both ways (v3.0.40), and the Malcantone stage of the Rally del Ticino, 12.2 km, also both ways (v3.6) |
| **Bus** (v3.6) | the *PastaAuto*, a yellow bus of the Ticino valleys: a configuration of the Wentward DT40L |
| **Police cars** (v3.6.3) | cantonal police (ETK 800 wagon) and municipal police (Cherrier Tograc) of Ticino, own livery, blue lights, two-tone siren |
| **Sounds** (v3.0.40) | the game's water sounds near the roads: rivers, streams and the lake shore, 174 places |
| **Villages** (v3.0) | shop fronts with signs and awnings on the shops, bars and restaurants OpenStreetMap records, 8 petrol stations with canopy, pumps and price totem, registered as the game's gas stations, 11,069 parking spots with white bays for the game's parked cars, shelters with benches at the bus stops, about 13,000 props of street life (bins, hydrants, café terraces, planters, mirrors, letter boxes, pallets), flower boxes and woodpiles at the houses |
| **Spawn points** | 30, one in every village |

## Troubleshooting

| Problem | What to do |
|---|---|
| The game stalls after loading, or the whole PC lags | The map needs a lot of memory (11.2 GB of RAM in use at the peak on Low settings, about 13.5 GB on High, 4.8-7.7 GB of video memory; more with the highest settings). Close the browser, Discord and other programs before loading it, and give Windows a large page file if the PC has 16 GB. |
| The level is missing from the Freeroam list, or loads the wrong version | Check that only one version of the map is in the `mods` folder (`magliaso_pura_v3.6.3.zip`, no other `magliaso_pura_v*.zip` and no `_skin.zip`) and that the zip is still zipped. |
| The map is missing from the Freeroam list after updating the game | The game switches every mod off after an update: enable the map in the mod manager. |
| The first load is slow | That is normal: the game converts the shapes once (v3.6: 81 s with an empty cache in the test), then loads faster. |
| After updating, parts of the map still look like the old version | The game may still show shapes it converted for the old zip. Delete the `temp/levels/magliaso_pura/` folder in the game's user folder (the one that holds `mods`) and load the level again. |
| Low frame rate in meadows and gardens | The grass is the game's own groundcover: lower the vegetation quality in the game's graphics settings. |
| A road ends in the middle of nowhere | Some roads leave the modelled area and stop at its edge; beyond it there is only terrain. See [Known limitations](#known-limitations). |

Problems that only concern older versions (v3.0 on BeamNG.drive 0.40, for example) are in the [CHANGELOG](CHANGELOG.md#v3040-20-october-2026).

Found something wrong on the map? Open an [issue](https://github.com/wintrymichi/magliasinaNG/issues) with the place (village and road) and, if you can, a screenshot.

## Known limitations

These are the limitations of the Malcantone; those of Ticino are [above](#the-ticino-map) and in its [release notes](https://github.com/wintrymichi/magliasinaNG/releases/tag/ticino-nightly). Most have an issue where the details, the places and the possible fix are tracked.

| Limitation | Issue |
|---|---|
| Some kerbs and edges of the asphalt are still steps of a few centimetres that hit the car hard. Since v3.6.1 the tyres do not burst there, but rims and suspension can break. | — |
| v3.6: some steps and low rows of teeth in the asphalt where two pieces of road with different slopes meet, and small faults beside the roads (trunks at the top of a wall, tufts off a steep bank). The [list of known problems](docs/problemi_noti.md) has examples with their coordinates. | — |
| Not yet reviewed in the game: the river water, the grip of the paving, the street lamp lights at night. | [#8](https://github.com/wintrymichi/magliasinaNG/issues/8) |
| Palms, grass density and vineyard row spacing are estimates. Where OpenStreetMap gives no surface, swissTLM3D applies. | [#9](https://github.com/wintrymichi/magliasinaNG/issues/9) |
| The plinth of a few houses blocks a trail (12 blocked trail points instead of 10, for example in an alley below Pura). | [#10](https://github.com/wintrymichi/magliasinaNG/issues/10) |
| Façades: windows, balconies and doors are plausible but not copied one by one (v3.0.40 can measure them from open street photos, but the detector still misses about half, so that is off); some colours measured in shadow are wrong; arcades and storey-high plinths are not modelled; exposed stone only on the churches known from photos (a church and its tower in one survey building get one material: San Cristoforo in Caslano is all plaster; the nave of Bedigliora is drawn like the houses of its block). | [#11](https://github.com/wintrymichi/magliasinaNG/issues/11) |
| Yards on two levels become steep ramps beside the road (for example in Caslano). | [#12](https://github.com/wintrymichi/magliasinaNG/issues/12) |
| Some buildings have walls under only part of the roof (a shed in Pura). | [#13](https://github.com/wintrymichi/magliasinaNG/issues/13) |
| Guardrails and wall materials only where the panoramas see them; 736 walls stay stone. | [#14](https://github.com/wintrymichi/magliasinaNG/issues/14) |
| The drive test still reports spots to fix: the steep junction in Castelrotto, Via Giuseppe Soldati, the bridge ends on Via Mondonico and Via Roncaccio, the level crossing on Via Grumo, the corridor edges. | [#15](https://github.com/wintrymichi/magliasinaNG/issues/15) |
| Photo/map review: 116 places checked, 20 differences still to be looked at. | [#17](https://github.com/wintrymichi/magliasinaNG/issues/17) |
| On the Italian side there is only terrain and landscape: no roads, buildings or trees beyond the Ponte Tresa border bridge. | [#18](https://github.com/wintrymichi/magliasinaNG/issues/18) |
| Tunnels are not built: roads and the railway stop at the portals. | [#19](https://github.com/wintrymichi/magliasinaNG/issues/19) |
| One-way streets only where OpenStreetMap records them. | [#20](https://github.com/wintrymichi/magliasinaNG/issues/20) |
| Road signs only where OpenStreetMap maps them or records the rule that needs them: signs nobody mapped that no rule implies are missing (direction signs only at the junctions with the main roads, since v3.0.40); 35 plates of the cantonal road keep a single colour; the general 50 has no village name in the communes of several villages. | [#21](https://github.com/wintrymichi/magliasinaNG/issues/21) |
| v3.0: tested in the game (frame rate, memory, the new features). The façade of the Panetteria Magliasino at Magliaso Paese (a block of the survey made of several houses) still has no windows on its street side. On the Strada Cantonale between Magliaso and Agno, at the foot of some retaining walls on the hill side, the ground rises in a slope against the wall as in the terrain model. The twin bridges of the Strada Cantonale over the Magliasina keep the two decks of v1.1 with the gap between them. 92 bus stops have no room for a shelter beside the road. The parked cars need the game's traffic with parked vehicles on. The AI driver stopped at a few spots in v2.8 (Mugena, Vezio, Miglieglia, Pura): spots to look at, not roads you cannot drive (see *Quality and verification*). | — |
| v3.0.40: the AI traffic stalls. In the game test the 12 cars stopped within one or two minutes and never moved again: they gather around the player's car standing still. At the level's default spawn, which is on the carriageway of the cantonal road just before the Magliaso roundabout, six cars queued in one line behind it, undamaged, and waited for it until the end of the test (10 minutes); at two give-way points cars ran into each other. The game moves only cars that are far from the player and out of sight (2 of 12), so the jam never clears. With the player's car standing on the open cantonal road it was the same: all 12 stopped within 133 m of it, none at a signal. **Still broken in v3.1:** in its game test 13 cars queued behind the player's car parked on the Magliaso bridge and then ran into the traffic island at the roundabout exit; 8 of 12 cars were damaged within 2 minutes. **Still broken in v3.1.1** (not re-tested with traffic; a single AI car on a route got stuck once at the Magliaso roundabout). To fix: the spawn points beside the road, the give-way junctions and islands, a test with the player driving. v3.3 rebuilt the AI road network (`ai_graph`: explicit junctions instead of the game joining roads that only pass close to each other, closed roundabouts, lanes off kerbs and islands, the traffic on the bridge decks); in the game test the cars turned on the spot and reversed far less often, but they still crash now and then at junctions and hairpins and the queue behind them stops. | [#83](https://github.com/wintrymichi/magliasinaNG/issues/83) |
| v3.0.40: the time trials were not driven in the game test (the screenshots stand on their routes), and the sounds of the water were not listened to. BeamNG.drive 0.40 has no church bells, birds or crickets. The open street photos were analysed only around Pura, Miglieglia and Novaggio, and the façades measured from them are off (the detector misses about half of the windows). The slipway at Caslano goes on under the lake (fixed for v3.1). | [#84](https://github.com/wintrymichi/magliasinaNG/issues/84) |
| Within about 12 m the far trees (v2.7) look almost black. No road comes that close to them, but on foot or off-road you can see it. | [#30](https://github.com/wintrymichi/magliasinaNG/issues/30) |
| Magliaso bridges over the Magliasina: at the south-east corner of the main deck, over the river bank, the deck meets the road with a step of up to 0.4 m over about 1.5 m, and at the west corners of the upstream bridge with 6-8 cm. Both are outside the lanes. | – |
| v3.1: under the FLP at the Via Golf underpass (Caslano - Magliaso) the two footways beside the road lie about 2 m above the road, and the rail deck is 2.9 m over the road at its north edge. The footways are fixed in the code for the next build. The 8 marked crossings added at bus stops keep a 12 cm kerb. | – |
| v3.1, seen in the game test: some walls of the Magliaso–Pura Cantonale (the hairpin, a cut above Magliaso) still have saw-tooth tops; the Via Golf underpass deck is a flat grey slab with no texture; the new traffic island posts miss two materials (`mp_island_reflector`, `mp_island_beacon`); grass tufts grow on the asphalt of the Ponte Tresa bridge at its Italian end; large angular wall blocks beside the Cantonale near Magliaso. In the v3.1.1 game test the island materials load, the Ponte Tresa deck has no grass and the Via Golf deck is concrete; the footways under the Via Golf deck still stand above the road, and light grey wall ends stand at the foot of some cuts of the Magliaso–Pura Cantonale. The game also warns that its bindless material slots are full (8,192) and finds no licence plate template for the level. | [#85](https://github.com/wintrymichi/magliasinaNG/issues/85) |

A known limitation is fixed? It leaves this table and goes into the [CHANGELOG](CHANGELOG.md) of the version that fixes it.

## Community showcase

<div align="center">

<a href="https://www.youtube.com/watch?v=611OeMxV-nE"><img src="https://img.youtube.com/vi/611OeMxV-nE/maxresdefault.jpg" alt="Lost in Switzerland: Malcantone in BeamNG.drive, video by Thin Soldier on YouTube" width="720"></a>

**▶ [Watch "Lost in Switzerland: Malcantone" by Thin Soldier on YouTube](https://www.youtube.com/watch?v=611OeMxV-nE)**

<a href="https://www.youtube.com/watch?v=XpfJc0TNXfE"><img src="https://img.youtube.com/vi/XpfJc0TNXfE/maxresdefault.jpg" alt="From Magliaso to Novaggio in BeamNG.drive, video by Christian Demarta on YouTube" width="720"></a>

**▶ [Watch "Magliaso – Novaggio" by Christian Demarta on YouTube](https://www.youtube.com/watch?v=XpfJc0TNXfE)**

<a href="https://www.youtube.com/watch?v=QTmGnOD0CQQ"><img src="https://img.youtube.com/vi/QTmGnOD0CQQ/maxresdefault.jpg" alt="Malcantone in BeamNG.drive: showcase video by passengerpigeon20 on YouTube" width="720"></a>

**▶ [Watch the showcase by passengerpigeon20 on YouTube](https://www.youtube.com/watch?v=QTmGnOD0CQQ)**

</div>

A big **thank you to [Thin Soldier](https://www.youtube.com/watch?v=611OeMxV-nE)** for 24 minutes around Magliaso, Pura and the places nearby.

**Thank you to [Christian Demarta](https://www.youtube.com/watch?v=XpfJc0TNXfE)** for the drive from Magliaso to Novaggio, six minutes with a few crunched gears.

A big **thank you to [passengerpigeon20](https://www.youtube.com/watch?v=QTmGnOD0CQQ)**, who took the map for a drive and made this showcase on their own. Seeing the Malcantone through someone else's eyes, on roads built one wall and one kerb at a time, is the best reward this project could get. Grazie mille! 🙏

Made your own video, screenshots or a cruise on the map? Open an [issue](https://github.com/wintrymichi/magliasinaNG/issues) or write to [info@wintrymichi.ch](mailto:info@wintrymichi.ch) and it may end up here too.

## Credits

- [**wintrymichi**](https://github.com/wintrymichi): creator and maintainer of the map.
- [**LoJaeggli09**](https://github.com/LoJaeggli09) (Elia Jaeggli): the v2.8 additions (street lamps, catenary, piers and boats, house details, roadside furniture, the release workflow).
- [**ginobaby**](https://github.com/ginobaby) (popular cat): the first v3 build (smooth curved roads and walls, the v3 polish).
- **rayselmoni**: the livery and the Ticino number plate of the yellow bus (*PastaAuto*, a configuration of the Wentward DT40L).
- **Thin Soldier**: the video "Lost in Switzerland: Malcantone" ([watch it on YouTube](https://www.youtube.com/watch?v=611OeMxV-nE)).
- **Christian Demarta**: the video "Magliaso – Novaggio" ([watch it on YouTube](https://www.youtube.com/watch?v=XpfJc0TNXfE)).
- **passengerpigeon20**: a showcase video of the map, made on their own ([watch it on YouTube](https://www.youtube.com/watch?v=QTmGnOD0CQQ)).

## Licence

The map, the mod and this repository are **free for non-commercial use** under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). You can play, share and modify them, provided you give appropriate credit, indicate any changes, and comply with the licence terms.

**Commercial use of my original work is not permitted without my prior written permission and a separate commercial licence, subject to a fee agreed in writing.** This includes selling or commercially redistributing the map or derivative mods, paid downloads, paywalls, paid bundles, subscriptions, and commercial services incorporating my work. Advertising-supported use may also require permission depending on the circumstances. To request a commercial licence, contact [**info@wintrymichi.ch**](mailto:info@wintrymichi.ch).

Third-party materials remain subject to their respective licences. OpenStreetMap data and extracts remain under the ODbL. The full terms are available in [`LICENSE`](LICENSE).

**Data sources:** © swisstopo, the official cadastral survey of Canton Ticino, the Federal Register of Buildings and Dwellings, © OpenStreetMap contributors (ODbL), Copernicus DEM; street-level photos only as a reference, never distributed. The full list with every licence and attribution is in [Licence, sources and credits](docs/sources_and_licences.md).

## More documentation

| If you want to… | Read |
|---|---|
| know how Ticino is built, installed and set up | [`beamng/ticino/README.md`](https://github.com/wintrymichi/magliasinaNG/blob/ticino/beamng/ticino/README.md) on the branch `ticino` |
| see the pictures of every version | [`docs/gallery.md`](docs/gallery.md) |
| see what changed in each version, with its requirements and measures | [`CHANGELOG.md`](CHANGELOG.md) |
| read the notes of a single release | [`docs/release/RELEASE_v2.7.md`](docs/release/RELEASE_v2.7.md) and the other `RELEASE_v*.md` in [`docs/release/`](docs/release) |
| know how the map is made, and the panorama dataset it started from | [`docs/how_the_map_is_made.md`](docs/how_the_map_is_made.md) |
| know how the map is checked | [`docs/quality_and_verification.md`](docs/quality_and_verification.md) |
| read the full licence, every data source and its attribution | [`docs/sources_and_licences.md`](docs/sources_and_licences.md) |
| find a file of the repository | [`docs/repository_layout.md`](docs/repository_layout.md) |
| see every road sign placed in v2.7 | [`beamng/verifica/signs_v2.7.json`](beamng/verifica/signs_v2.7.json) |
| run the pipeline, or understand what each script does | [`beamng/README.md`](beamng/README.md) |
| know what's in the level and how accurate it is (this text also ships inside the mod) | [`beamng/pipeline/README_livello.md`](beamng/pipeline/README_livello.md) |
| look at the road-by-road review against the street photos | [`beamng/verifica/REVISIONE.md`](beamng/verifica/REVISIONE.md) |
| see the status of every road and village | [`beamng/verifica/STRADE.md`](beamng/verifica/STRADE.md), [`beamng/verifica/ZONE.md`](beamng/verifica/ZONE.md) |
| use the Windows launcher, or look at its code | [`beamng/launcher`](beamng/launcher), [launcher release](https://github.com/wintrymichi/magliasinaNG/releases/tag/launcher) |
