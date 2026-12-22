# Piano: Ticino a blocchi di terreno da 4 km²

*Studio del 2026-10-26, copiato dal documento di progetto.*
## In breve

Il Ticino intero si divide in **blocchi di terreno da 1.920 x 1.920 m (3,7 km²)** alla stessa griglia di 1,5 m di oggi: in tutto circa 760 blocchi con terra dentro. Ne servirebbero 4 km² esatti, ma 1.920 m è la misura vicina che torna con i punti da 1,5 m e con i quadrati da 384 m degli oggetti. Nel gioco c'è sempre un solo terreno vero, da 3 x 3 km, ricomposto da 4-9 blocchi attorno all'auto e spostato ogni 384 m. È l'opzione A scelta il 23.10, con il blocco come unità di dati e di build.

- **Dettaglio:** vicino all'auto è identico a oggi (stesso terreno, materiali, erba, mesh, alberi). Lontano si vede la stessa cosa, ma senza collisione. Quello che oggi c'è solo nel Malcantone (foto, correzioni a mano) va recuperato con dati nuovi: vedi sotto.
- **Costo:** stima di 150-250 ore di build sul PC, 30-75 GB da scaricare per tutto il cantone, mesi di lavoro a fasi.
- **Rischio principale:** lo scatto a ogni spostamento, perché oggi ci sono troppe collisioni (circa 1 s se si tenessero tutte). Va misurato nella fase 0.

Raccomandazione: stesso repo, e come prima zona la mappa di oggi rifatta a blocchi. Deve sembrare identica alla v3.1.1; poi il Luganese.

## I blocchi

| Cosa | Scelta | Perché |
| --- | --- | --- |
| Blocco di dati | 1.920 x 1.920 m = 1.280 x 1.280 punti a 1,5 m (3,7 km²) | Con 2.000 m i punti non tornerebbero (1.333,3). 1.920 m = 5 quadrati da 384 m, la stessa griglia degli oggetti di oggi |
| Contenuto di un blocco | altezze già scavate sotto le strade, strati del terreno, oggetti in 25 quadrati da 384 m (`.cdae`), alberi come Forest, strade AI | Il gioco deve solo leggere file pronti, non calcolare niente |
| Terreno attivo nel gioco | un TerrainBlock da 2.048 x 2.048 punti a 1,5 m (3,07 km), ricomposto dai blocchi attorno all'auto | Ne collide uno solo. Lo scambio di un 2.048² è stato misurato a 92 ms in BeamNG.Earth |
| Quando si sposta | quando l'auto esce dal quadrato da 384 m centrale, cioè ogni 11 s circa a 120 km/h | L'auto resta sempre ad almeno 1,1 km dal bordo del terreno |
| Oltre il terreno attivo | i blocchi vicini come mesh senza collisione, con gli stessi colori, fino a 5-10 km; poi l'orizzonte di `backdrop.py` | Il panorama è quello di oggi |
| Collisioni | solo i quadrati da 384 m attorno all'auto (circa 1,2 x 1,2 km); gli altri oggetti sono visibili ma nascosti durante il ricalcolo, come fa EarthNG | Oggi ci sono circa 0,8 M triangoli di collisione per km²: 9 km² vorrebbero dire circa 1 s di scatto, 1,4 km² circa 0,15 s |
| Origine | il mondo viene riportato all'origine ogni circa 15 km | Il Ticino misura circa 62 x 93 km; oltre 15 km la precisione cala |

I blocchi sono l'unità di build e di download: una correzione nella pipeline ricostruisce solo i blocchi toccati. Il [piano con i chunk](https://claude.ai/artifact/RNgg2cyGKsxMDjqmJXcJJj) da 1,54 km per la mappa attuale diventa la fase 1 di questo.

## Senza perdere dettaglio

Lo streaming in sé non toglie niente vicino all'auto. Il dettaglio si perde solo dove mancano i dati, e i dati si possono recuperare quasi tutti.

**Identico a oggi, ovunque in Ticino:** rilievo a 1,5 m scavato sotto le strade, strati e colori del suolo, erba del gioco, strade, marciapiedi, cordoli, muri, ponti, edifici LOD2 con facciate, ogni albero misurato, segnaletica dall'ortofoto, usura e tombini. Sono tutti dati nazionali o cantonali che coprono già tutto il Ticino.

**Cambia la forma, non il dettaglio:**

- La segnaletica e l'usura diventano mesh invece di DecalRoad, perché le DecalRoad si ritagliano a ogni spostamento del terreno.
- Mappa grande, punti di partenza e gare vanno rifatti nel mod.
- Oltre circa 1,5 km il suolo è una mesh senza collisione. Oggi lì non ci arrivi comunque in pochi secondi, e l'erba del gioco si ferma già a 120 m.

**Da recuperare fuori dal Malcantone** (oggi viene dalle panoramiche o da correzioni a mano):

| Cosa | Fonte nuova | Prezzo |
| --- | --- | --- |
| Guard rail, ringhiere, pali | nuvola di punti LiDAR di swisstopo (swissSURFACE3D, classi già separate) + Mapillary | modulo nuovo, circa 1 settimana; dati +100-200 GB grezzi |
| Altezza e materiale dei muri | LiDAR per l'altezza, ortofoto da 10 cm e Mapillary per il materiale | taratura sul Malcantone, dove sappiamo la risposta |
| Lampioni | ortofoto 10 cm (teste e ombre) + OSM | modulo nuovo |
| Gallerie | modulo nuovo (portali, volta, luci, buco nel terreno), il Gottardo escluso | 2-3 settimane |
| Revisione a occhio | `check_level` su ogni blocco + render automatici di confronto con le foto aperte, come nella revisione visiva della v3.1 | tempo: mesi di thread per tutto il cantone |

La revisione a mano è l'unica cosa che non scala. Gli errori corretti qui zona per zona (scalini, denti nei muri, buchi) torneranno in posti nuovi, e li troveranno i controlli automatici, non michi in gioco.

## Numeri

Sono stime grossolane, ricavate dalla v3.1.1 (58,6 km², zip da 1,58 GB, build da 4 h 43 min) e scalate per area. Il pilota della fase 1 le sostituisce con misure.

| Voce | Stima | Come la ricavo |
| --- | --- | --- |
| Blocchi | circa 1.600 nella griglia del riquadro (62 x 93 km), circa 800 con terra ticinese | 2.812 km² / 3,7 km², più i bordi |
| Terreno di tutto il cantone | circa 2 GB compressi | 1.280² punti x 3 byte per blocco, compressi |
| Download totale | 30-75 GB, in pacchetti per zona da meno di 2 GB | 27 MB/km² di oggi; montagna e bosco pesano molto meno dei paesi |
| RAM e VRAM nel gioco | come oggi o meno (13 GB a livello caricato oggi) | dipende dal raggio caricato attorno all'auto, non dall'area del cantone |
| Caricamento iniziale | meno di oggi (152 s): solo i blocchi attorno al punto di partenza | da misurare nella fase 0 |
| Dati grezzi | circa 100 GB (rilievi 0,5 m, edifici, ortofoto, TLM, misurazione ufficiale) + 100-200 GB di nuvola LiDAR per guard rail e muri | circa 3.300 tessere swisstopo da 1 km |
| Build | 150-250 ore sul PC Linux, a blocchi o a gruppi di blocchi | 4,8 min/km² di oggi; la montagna costa meno, le città di più |

Il PC ha 14 GB di RAM per la build e un SSD da 1 TB: dati grezzi, cache e livelli costruiti di tutto il Ticino ci stanno a fatica. Si costruisce una zona alla volta e si cancellano i grezzi già usati.

## Repo

Stesso repo, nessun repo nuovo. La pipeline è una sola, e quasi tutto dipende da due costanti, l'area (`area.py`) e l'origine con il quadrato di terreno (`config.py`), che diventano parametri di zona.

- `beamng/pipeline/` resta comune. Nuovi: il passo `blocks`, che taglia una zona costruita in blocchi, e il mod di streaming in `beamng/ticino/mod/`.
- `beamng/ticino/zone/<nome>.json` per zona: poligono, origine, blocchi.
- Release con tag a parte (`ticino-v0.1`, ...), così Magliasina v3.x continua come oggi finché il Ticino non la sostituisce.
- I dati costruiti non vanno in git: solo nelle release, un pacchetto per zona.

## Fasi e decisioni

Le durate sono stime. Ogni fase parte solo se la precedente ha passato il controllo.

| Fase | Cosa | Durata | Controllo per passare oltre |
| --- | --- | --- | --- |
| 0. Prova del motore | Sul PC, con la v3.1.1 tagliata a mano in blocchi: scambio del terreno da 2.048² a 1,5 m, erba, oggetti `.cdae`, ricalcolo delle collisioni, origine mobile, a 120 km/h, 30 fps | 2-3 giorni | scatto sotto 150 ms ogni 384 m, nessuna caduta dal terreno |
| 1. Malcantone a blocchi | Passo `blocks` + mod; la mappa di oggi in streaming | 2-3 settimane | identica alla v3.1.1 nei render e nei 20 punti di screenshot, caricamento più rapido |
| 2. Moduli per il dettaglio | Guard rail e muri dal LiDAR, lampioni, gallerie, tarati sul Malcantone | 4-6 settimane | sul Malcantone ritrovano quello che le panoramiche hanno dato |
| 3. Luganese e Vedeggio | Prima zona nuova (circa 150 km²) | 2-4 settimane | `check_level` pulito, giro di prova in gioco |
| 4. Sottoceneri, poi Sopraceneri | Zona per zona, A2 compresa | mesi | come la fase 3 |

Decisioni per te:

- [ ] Blocchi da 1.920 m (3,7 km², a 1,5 m come oggi), oppure 2.048 m a 1 m (4,2 km²)? Con 1 m il terreno è più fine, ma va ritarata tutta la pipeline e la build costa circa 2 volte. Consiglio 1.920 m.
- [ ] Avvio la fase 0 sul PC principale?
- [ ] Va bene riusare il codice MIT di BeamNG.Earth ed EarthNG, citando gli autori?
- [ ] Dettaglio pieno ovunque, anche sopra il limite del bosco e nei boschi lontani dalle strade? Raddoppia download e build, e lì si vede poco.
- [ ] Gottardo autostradale (17 km) escluso?

Documenti collegati: [Tutto il Ticino a chunk](https://claude.ai/artifact/GJ293eEniLtfvaxeZMZzoY) (misure del motore e fonti) e [Mappa attuale a chunk](https://claude.ai/artifact/RNgg2cyGKsxMDjqmJXcJJj).
