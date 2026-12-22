# Piano: switzerlandNG più veloce

*Studio del 2026-11-09, copiato dal documento di progetto.*
## Sintesi

Sì: una mappa si può costruire in circa la metà del tempo, senza perdere dettaglio. Oggi l'ultima build dell'Axenstrasse (32.8 km²) ha impiegato 61 min di passi (70 min sul runner GitHub), Vitznau 33 min, Montreux 27 min, e anche Sisikon da 0.9 km² su Windows 18 min.

Il tempo non segue l'area: ogni build lavora su un terreno di 8192 × 8192 punti (12.3 km di lato) anche per un'area piccola, scarica tutto in fila, e i passi più pesanti (pelle delle scarpate, bosco, tunnel, zip) usano un solo core.

Ordine consigliato, dal guadagno più sicuro al più rischioso:

1. **Download in parallelo e più cache** (−3…−10 min per build, rischio basso).
2. **Passi pesanti su più core**: steep\_skin, forest\_mosaic, buildings, zip (−25…−35 % della parte di rifinitura, rischio medio per la RAM).
3. **Terreno grande quanto l'area** (aree piccole da 18 a circa 6-8 min, rischio medio: tocca valori fissi della pipeline).
4. **Per i test su GitHub**: cache dei dati, runner sul server di build (−5…−15 min per test, e niente coda).
5. **Rifiniture in parallelo per gruppi indipendenti** (−20…−30 %, rischio alto: l'ordine dei 49 passi conta).

## Dove va il tempo oggi

La rifinitura (49 passi) è sempre la parte più lunga, poi download e stage. Minuti per gruppo, dai `build.json` delle build di prova sulla release bozza builder-test (runner GitHub da 4 core, 7-8 novembre):

| Area | km² | Download | Preparazione dati | Stage | Rifinitura | Zip e resto | Totale |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Axenstrasse Sisikon | 32.8 | 14.7 | 3.0 | 10.1 | 29.8 | 3.0 | 60.6 |
| Vitznau Gersau | 17 | 5.4 | 1.4 | 7.3 | 17.0 | 1.7 | 32.7 |
| Montreux Chillon | 8.7 | 6.5 | 0.8 | 8.0 | 11.3 | 0.5 | 27.0 |
| Sisikon (Windows) | 0.9 | 4.4 | 0.5 | 6.3 | 6.0 | 0.5 | 17.6 |

Cosa dicono i numeri:

- **Costo fisso**: 0.9 km² su Windows impiegano 18 min. Lo stage terrain prende 73 s per 0.9 km² e 78 s per 32.8 km², buildings 127 s contro 111 s, steep\_skin 62 s per 24 tile. È il terreno da 8192² punti (12.3 km) che ogni passo carica e riscrive.
- **Download in fila**: swisstopo, catasto, swissTLM3D, GWR e OSM partono uno dopo l'altro. Sull'Axenstrasse OSM da solo ha preso 9 min (il file svizzero di Geofabrik, 0.5 GB, scaricato lento); su Vitznau e Montreux 1 min.
- **Un core solo** nei passi grossi: steep\_skin 8.7 min (483 tile), tunnels 3.1, unpaved 2.2, paved\_edges 2.1, forest\_mosaic 1.9, zip 2.8. Solo roads (NET\_WORKERS) e optimize (OPT\_WORKERS) usano più processi, e su Windows nemmeno roads.
- **Passi piccoli**: 28 dei 49 passi durano meno di 15 s, insieme circa 3 min; ognuno è un processo nuovo che rilegge il livello.
- **Zone dense**: per la zona di Lugano (ti\_1\_0) la sola rete stradale prendeva 81 min su un core e buildings 36 min; lì il collo di bottiglia è roads, non il terreno.
- **Test su GitHub**: altri circa 9 min per test (preparazione disco e swap 2 min per job, artifact di passaggio 3 min, upload), e la cache dei download è vuota a ogni run.

## Le misure, con vantaggi e limiti

I guadagni sono stime dai tempi qui sopra, non misure: ogni misura va provata con una build prima e dopo sulla stessa area.

### 1. Download in parallelo e cache più ampia

I sei download partono insieme invece che in fila; la cache del PC tiene anche gli strati nazionali di swissTLM3D (oggi letti di nuovo dal pacchetto da 4-5 GB a ogni build, 1.4-2.5 min); OSM scarica l'estratto italiano solo se l'area è vicina al confine (già così) e ritaglia una volta sola un estratto svizzero filtrato sui tag che la pipeline legge.

- **Vantaggi**: download da 5-15 min a circa il più lento dei sei (2-9 min); dalla seconda build sullo stesso PC swissTLM3D e OSM quasi a zero. Nessun effetto sul livello: i file sono gli stessi.
- **Limiti**: i server (geodienste.ch, data.geo.admin.ch) possono rallentare o rispondere 429 con troppe richieste insieme: massimo 3-4 connessioni per server. La cache occupa 1-3 GB in più sul disco. Se Geofabrik è lento la prima build resta lenta.

### 2. I passi pesanti su più core

steep\_skin, forest\_mosaic, unpaved, paved\_edges e tunnels lavorano già a tile (steep\_skin 483 tile): le tile vanno a un pool di processi come fa già roads. buildings (156 tile) lo stesso. Lo zip comprime i file in parallelo (zlib lascia libero il GIL).

- **Vantaggi**: con 3 processi la rifinitura dell'Axenstrasse da 30 a circa 20 min, steep\_skin da 8.7 a circa 3.5 min, zip da 2.8 a circa 1 min. Nelle zone dense (Lugano) buildings da 36 a circa 13 min.
- **Limiti**: ogni processo tiene una copia dei dati del livello: sul PC da 14 GB optimize con 14 processi ha già fatto scattare l'OOM killer, e la pelle intera in una TriSurface è stata uccisa a 15 GB. Il numero di processi va scelto dalla RAM, come fa system.workers. Su Windows non c'è fork: i processi partono con spawn, ripartono da zero e rileggono i dati, quindi lì il guadagno è minore. Il risultato deve restare identico byte per byte (tile scritte in ordine), altrimenti le build non si confrontano più.

### 3. Terreno grande quanto l'area

Oggi ogni livello ha un TerrainBlock di 8192² punti a 1.5 m (12.3 km). Per un'area fino a circa 2 km basterebbe 2048² (3 km), fino a 4 km 4096² (6.1 km); il resto della vista lo fa già lo stage backdrop.

- **Vantaggi**: le aree piccole sono le più penalizzate: Sisikon 0.9 km² da 18 a circa 6-8 min (terrain, buildings, steep\_skin, forest\_mosaic hanno ognuno circa un minuto fisso). Zip più piccolo (il .ter da 8192² pesa 128 MB) e caricamento in gioco più rapido.
- **Limiti**: 8192 e il passo di 1.5 m sono scritti in config.py e in molti punti della pipeline (la griglia del Malcantone, recenter.py, i test del Builder): va trovato e provato ognuno. Il terreno lontano diventa più povero: oltre 1.5-3 km dal bordo dell'area si vede solo il backdrop. Per aree oltre 4 km di lato non cambia nulla.

### 4. Meno costo per passo nella rifinitura

I 49 passi girano in una sola chiamata di build\_level.py che legge terreno e oggetti una volta e li passa ai passi (oggi su Linux ogni passo è un figlio con fork, su Windows un processo nuovo).

- **Vantaggi**: circa 2-4 min per build, di più su Windows; nessun cambio al livello.
- **Limiti**: l'app perde la ripresa “dal passo fallito” se non si tiene un checkpoint per passo; un passo che sporca la memoria condivisa sporca i successivi. Guadagno piccolo rispetto alle misure 1-3.

### 5. Rifiniture in parallelo per gruppi

I passi che toccano file diversi (per esempio lampioni e cartelli, o tetti e marciapiedi) girano insieme in 2-3 corsie.

- **Vantaggi**: un altro 20-30 % sulla rifinitura.
- **Limiti**: l'ordine dei 49 passi è voluto e CLAUDE.md elenca molte dipendenze nascoste (roof\_posts prima di parking e street\_life, road\_wear prima di yard\_wear, sidewalks e road\_age che leggono le mesh l'uno dell'altro, skin\_grass non idempotente). Ogni passo dovrebbe dichiarare cosa legge e cosa scrive. È la misura con più rischio di errori silenziosi: la farei per ultima, solo se le altre non bastano.

## Le build di prova su GitHub

Queste non cambiano l'app per gli utenti, ma accorciano ogni giro di correzione (l'Axenstrasse ne ha richiesti sei).

| Misura | Guadagno stimato per test | Limiti |
| --- | --- | --- |
| actions/cache sulla cartella cache dei download (tile swisstopo, OSM, GWR) | 3-10 min | Cache da 10 GB al massimo per repo, per branch; la prima run di un'area nuova scarica comunque |
| Un job solo invece di stages + finish | circa 5 min (artifact da 3 min, disco e swap 2 min) | GitHub ferma un job dopo 6 h: va bene per aree come Axenstrasse, non per zone dense come Lugano |
| Runner self-hosted sul server di build | 10-30 min secondo i core del server, niente coda | Serve installarlo e tenerlo acceso; il server lavora anche sul Ticino; una run da push esegue codice del branch sul server |
| “\[builder finish\]” per ogni correzione delle rifiniture (già c'è) | 25-30 min per giro | Solo per correzioni dei passi di rifinitura, l'artifact dura 3 giorni |

La misura 1 dell'elenco sopra (download in parallelo) vale anche qui.

## Ordine dei lavori e come misurare

Ogni misura entra con una build prima e dopo sulle stesse tre aree (Axenstrasse, Vitznau, Sisikon su Windows), confrontando i tempi per passo del build.json e il livello: stessi conteggi nei report e, dove promesso, lo stesso zip byte per byte.

1. Download in parallelo + cache swissTLM3D e OSM filtrato (misura 1), e la cache su GitHub. Circa 1 giorno.
2. Pool di processi in steep\_skin, buildings e zip, poi forest\_mosaic, unpaved, paved\_edges, tunnels (misura 2). Circa 2-3 giorni, un passo alla volta, guardando la RAM nel log \[mem\].
3. Terreno da 2048² o 4096² per le aree piccole (misura 3), prima su Sisikon. Circa 2-3 giorni, poi un giro in gioco per vedere bordo e backdrop.
4. Un processo per tutta la rifinitura (misura 4), se dopo i punti 1-3 serve ancora.
5. Corsie parallele (misura 5) solo con le dipendenze dei passi scritte.

Obiettivo indicativo dopo i punti 1-3 (stime): Axenstrasse da 61 a circa 30-35 min, Vitznau da 33 a circa 18-20, Sisikon da 18 a circa 6-8. Le stime dell'app (0.25 + 0.012 h/km² … 0.4 + 0.07 h/km²) vanno rifatte dopo: già oggi l'Axenstrasse ha impiegato 61 min contro i 38 della prima prova, probabilmente per i passi arrivati nel frattempo (guard rail, rail\_walls, tagli delle gallerie) e per OSM lento quel giorno.

## Cosa non farei

- **Togliere dettaglio per guadagnare tempo** (meno alberi, niente pelle delle scarpate, rifiniture saltate): è contro l'obiettivo “almeno il dettaglio del Malcantone”.
- **Alzare i processi senza guardare la RAM**: è già costato un OOM sul PC da 14 GB e una sessione persa. Il default deve restare prudente, con “high” solo da 48 GB.
- **Precalcolare e scaricare pezzi di livello pronti dal nostro server**: sarebbe la via più veloce, ma vuol dire ospitare dati derivati di swisstopo e dei catasti cantonali, con le loro condizioni d'uso, e un server da pagare. Ha senso solo dentro il piano freemium, non ora.

Da verificare prima di iniziare: quanti core e quanta RAM ha il server di build, e se vuoi che le note su questi tempi (61 min invece di 38) vadano nel CLAUDE.md del branch switzerland-builder.
