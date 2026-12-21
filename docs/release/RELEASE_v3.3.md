**MagliasinaNG v3.3** for BeamNG.drive 0.41. **Two zips, both go in the mods folder:** `magliaso_pura_v3.3.zip` (the map) and `magliaso_pura_v3.3_skin.zip` (the cut slopes, in a zip of its own because GitHub takes at most 2 GB per file). First disable or remove every other `magliaso_pura_*.zip` (v3.2, nightlies, test zips: it is the same level), and delete `temp/levels/magliaso_pura/` in the game's user folder. After a game update BeamNG switches every mod off: enable both in the mod manager. With the [launcher](https://github.com/wintrymichi/magliasinaNG/releases/download/launcher/MagliasinaNG.exe) choose *Stable* and press *Update*.

The hand-made buildings release: the stations, town halls, shops, hotels and petrol stations you know from the real Malcantone, modelled one by one from street photos and the aerial photo instead of the generic houses the pipeline makes. Every shop and company name is a parody. On top of that, a rebuilt road network for the AI traffic.

## What is new
- **Hand-modelled buildings at 22 places** (shapes, roofs, signs and shop fronts from Mapillary street photos and SWISSIMAGE):
  - **Magliaso:** the three petrol stations on the Cantonale (with the tyre shop next to the third), the buildings round the McDonald's, the row of houses by Da Renato, the FLP station and the Magliaso Paese stop, the club house of the Golf Club Lugana;
  - **Caslano:** the FLP stop with the supermarket and the post office, the centre with the supermarket, the bank and the post office, the town hall and the Piazza Lago, the Osteria del Battella and the lake front, the Albergo Gardenio;
  - **Ponte Tresa:** the FLP terminus under its car park deck, the lake front from the bank to the customs, the lake-front hotel with the Ristorante Baia, the Hotel Villa del Soli;
  - **Agno:** the bank on the square and the FLP station; **Pura:** the houses along the Cantonale; **Neggio:** the town hall; **Castelrotto:** the Ospedale Malcantonese; **Breno:** the town hall of Alto Malcantone and the village shop; **Novaggio:** the centre with the pizzeria and the shop; **Bedigliora:** the wayside cross at the scuola media junction.
- **AI traffic road network rebuilt** ([#83](https://github.com/wintrymichi/magliasinaNG/issues/83), step `ai_graph`): the game no longer joins AI roads that only pass close to each other (an alley under the Cantonale, the two sides of a traffic island, the roads over and under a bridge): every junction is written out, roundabouts are closed rings, lanes are moved off kerbs, islands and posts, narrow, steep and private roads are kept for the player, and all 155 km of traffic roads are one connected network. The AI now drives on the bridge decks instead of under them, and in the test it turned on the spot and reversed far less often. Traffic cars still crash into each other now and then and block a junction: it is better, not finished.

## Performance
Not measured again: v3.3 is v3.2 plus the buildings (about 290 MB more in the map zip). v3.2 in the game (BeamNG.drive 0.41.0, RTX 4070, Normal, 1080p, empty cache): load 135 s, 20.7 GB of RAM in use (27.8 GB committed), 7.2 GB of video memory, 109-130 fps. All 22 places were loaded and photographed in the game on 18 December 2026 (BeamNG.drive 0.41.0), with no error of the level in the log.

## Known issues
- **AI traffic** ([#83](https://github.com/wintrymichi/magliasinaNG/issues/83)): much calmer than in v3.2, but cars still crash at some junctions and hairpins and the queue behind them stops.
- The car parks still have the old parking spots (the ones in front of the Coop of Magliaso are wrong); the fix is in the works.
- Via Golf underpass: the footways under the rail deck still stand above the road.

## Screenshots (in the game, BeamNG.drive 0.41)
![The AVYA petrol station at Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-fuel-avya.jpg)
![The ene petrol station at Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-fuel-ene.jpg)
![The third petrol station and the tyre shop](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-fuel-planit-gomme.jpg)
![The supermarket at the Caslano FLP stop](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-caslano-flp-shop.jpg)
![The Caslano FLP stop from the air](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-caslano-flp-aerial.jpg)
![The centre of Caslano](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-caslano-centre.jpg)
![The town hall of Caslano](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-caslano-municipio.jpg)
![The Osteria del Battella and the lake front of Caslano](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-caslano-battello.jpg)
![The Albergo Gardenio at Caslano](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-caslano-gardenia.jpg)
![The FLP terminus of Ponte Tresa](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-ponte-tresa-station.jpg)
![The lake front of Ponte Tresa](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-ponte-tresa-lakefront.jpg)
![A street on the lake front of Ponte Tresa](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-ponte-tresa-street.jpg)
![The hotel and the Ristorante Baia at Ponte Tresa](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-ponte-tresa-tresa-bay.jpg)
![The Hotel Villa del Soli](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-ponte-tresa-hotel.jpg)
![The FLP station of Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-magliaso-flp.jpg)
![The buildings round the McDonald's at Magliaso](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-magliaso-mcd-block.jpg)
![The club house of the Golf Club Lugana](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-magliaso-golf-club.jpg)
![The houses along the Cantonale in Pura](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-pura-cantonale.jpg)
![The bank on the square of Agno](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-agno-bank.jpg)
![The FLP station of Agno](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-agno-flp.jpg)
![The Ospedale Malcantonese at Castelrotto](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-castelrotto-hospital.jpg)
![Breno with its town hall](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-breno.jpg)
![The centre of Novaggio](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-novaggio.jpg)
![Aranno from the air](https://raw.githubusercontent.com/wintrymichi/magliasinaNG/main/beamng/verifica/screenshots/v3.3/v33-aranno-aerial.jpg)
