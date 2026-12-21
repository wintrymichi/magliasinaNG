# Tutto il Ticino in BeamNG: piano di streaming a chunk

*Studio del 2026-10-23, copiato dal documento di progetto.*
## In breve

Sì, si può fare mantenendo il terreno del gioco, ed è l'opzione A scelta da michi: un solo TerrainBlock vero che segue l'auto. Non è un'idea da verificare da zero. Il mod [BeamNG.Earth](https://github.com/TecnaGamer/BeamNG.Earth) (licenza MIT, provato su BeamNG 0.40.3) lo fa già e ha misurato nel gioco ogni passaggio. Il blocco viene sostituito con un nuovo file `.ter` ogni poche centinaia di metri (26–38 ms per un blocco da 1024 punti, 92 ms per 2048), la collisione lo segue da sola nel frame successivo e l'erba del gioco (GroundCover) funziona. Ogni 15 km il mondo viene riportato verso l'origine senza che l'auto perda velocità, e anche il traffico AI del gioco gira su strade aggiunte a gioco avviato.

Come sarà rispetto a oggi:

- **Vicino all'auto, uguale.** Stesso terreno a 1,5 m, stessi materiali, stessa erba, stesse mesh di strade, muri e case prodotte dalla pipeline di oggi, stessi alberi.
- **Più lontano, diverso.** Il terreno del gioco copre solo 1,5–3 km attorno all'auto; oltre, il suolo è disegnato da tessere di mesh senza collisione, come lo sfondo di oggi ma più vicino. Il confine tra le due va nascosto.
- **Piccoli scatti.** Un frame da circa 40–100 ms a ogni spostamento del terreno, cioè ogni 5–20 secondi in velocità, più un caricamento continuo di oggetti. Va misurato con il nostro dettaglio, più pesante del loro.

I limiti che restano: collide un solo TerrainBlock (verificato), le DecalRoad vanno trasformate in mesh perché si ricalcolano a ogni spostamento del terreno, missioni e mappa grande vanno rifatte, e il resto del Ticino non avrà le foto e la revisione a mano del Malcantone. Costo stimato: 100–170 ore di build sul PC, pochi GB di dati per tutto il cantone, diversi mesi di lavoro a fasi.

## Da dove partiamo

La pipeline già costruisce un livello completo partendo da dati aperti, e quasi tutto ciò che fa dipende da due cose: il poligono dell'area (`area.py`) e un'origine con un quadrato di terreno (`config.py`). Generalizzarla a più regioni è soprattutto una questione di rendere questi valori parametri invece che costanti.

| Cosa | Oggi (v3.0.40) |
| --- | --- |
| Area giocabile | 58,6 km² |
| Terreno | 8192 × 8192 punti a 1,5 m = 12,3 × 12,3 km (151 km²), origine LV95 2710830 / 1094360 |
| Sfondo lontano | mesh senza collisioni fino a 24 km (`backdrop.py`) |
| Livello | 7,9 GB scompattato, zip 1,51 GB (circa 135 MB per km² di area giocabile) |
| Nel gioco (0.40.1, RTX 4070) | caricamento 230 s, picco 6,7 GB di RAM e 5,8 GB di VRAM, 62–134 FPS |
| Build completa | circa 3,5 h |
| Dati | swissALTI3D e swissSURFACE3D 0,5 m, swissBUILDINGS3D, SWISSIMAGE, swissTLM3D, misurazione ufficiale TI (geodienste.ch), GWR, OSM, WorldCover, Copernicus per l'Italia |

Cosa non si estende da solo a tutto il Ticino:

- Il percorso fotografico calibrato (`poses.json`), le foto Mapillary e le correzioni fatte a mano esistono solo per il Malcantone.
- I monumenti (`landmarks.py`) sono modellati chiesa per chiesa.
- Le gallerie sono saltate (`network.py`, `SKIP = {"Tunnel", ...}`). In Ticino ce ne sono molte: A2, Monte Ceneri, Leventina, valli. Serve un modulo nuovo.
- Autostrade A2/A13 con svincoli: la pipeline è fatta per strade cantonali e comunali.
- Città dense (Lugano, Bellinzona, Locarno): molti più edifici per km² del Malcantone.

## Cosa permette davvero BeamNG 0.40

Il motore non ha una "world partition": un livello carica tutto ciò che contiene all'avvio, e il terreno è uno solo. Quello che si può fare a pezzi lo si fa con un mod Lua.

| Tema | Cosa sappiamo | Fonte |
| --- | --- | --- |
| Dimensione del terreno | quadrato, potenza di due, da 128 a 8192 punti per lato | documentazione del formato `.ter` |
| Numero di terreni | ne può esistere più di uno, ma collide solo il primo: nel secondo l'auto affonda | BeamNG.Earth, misurato |
| Terreno creato a gioco avviato | `TerrainBlock()` + `importMaps`: 2048² in 213 ms | BeamNG.Earth, misurato |
| Terreno sostituito a gioco avviato | `terrainFile` + `postApply` con un `.ter` dal nome nuovo: 512² 10–15 ms, 1024² 26–38 ms, 2048² 92 ms; la collisione segue nel frame dopo senza ricalcolo | BeamNG.Earth, misurato |
| Ritocchi locali dell'altezza | `setHeight` + `updateGrid`, circa 5 ms per striscia; la fisica li prende da sola entro 0,5 s | BeamNG.Earth, misurato |
| Disegno del terreno | un blocco 4096² a 1 m costa +0,5 ms per frame | BeamNG.Earth, misurato |
| Erba (GroundCover) | funziona sul blocco mobile; a ogni spostamento le celle vengono rifatte: +15–30 ms in quel frame | BeamNG.Earth, misurato |
| Texture del terreno | cambiare la texture di base a gioco avviato costa 121 ms (725 ms in DDS): conviene un set di materiali fisso, come il nostro | BeamNG.Earth, misurato |
| Precisione lontano dall'origine | fisica in doppia precisione nello spazio del veicolo, disegno relativo alla camera; tra 8 e 16 km il passo è 0,98 mm, invisibile; le mappe ufficiali arrivano a 12,6–15,8 km dall'origine | studio di BeamNG.Earth su shader e Lua del gioco |
| Origine mobile | spostare tutti gli oggetti e l'auto (`setClusterPosRelRot`) in un frame: velocità e altezza continue, nessun danno, circa 50 ms | BeamNG.Earth, misurato |
| Oggetti a gioco avviato | TSStatic con forma già caricata 0,017 ms; forma nuova 1,3–3,1 ms; un `.cdae` scritto prima si carica in 1,9 ms contro 22 ms in DAE; Forest 3 µs per elemento | BeamNG.Earth ed EarthNG, misurato |
| Collisione | `be:reloadCollision` rifà tutto ogni volta: 13–17 ms con 5000 oggetti, circa 0,15 ms ogni 1000 triangoli di TSStatic; il terreno quasi non pesa | BeamNG.Earth, misurato |
| DecalRoad | a ogni spostamento del terreno vengono ritagliate tutte, circa 37 µs l'una | BeamNG.Earth, misurato |
| Traffico AI | `map.reset(nodi)` aggiunge una rete stradale a gioco avviato (100–160 ms per 5000 nodi); il traffico del gioco ci guida sopra | BeamNG.Earth, misurato |

Quasi tutte le misure vengono da BeamNG.Earth (BeamNG 0.39.4 e 0.40.3, Linux con Vulkan). Vanno ripetute sul PC di michi con Windows e DX12, ma partono da prove nel gioco, non da supposizioni.

## Cosa insegna BeamNG.Earth

BeamNG.Earth (di TecnaGamer, licenza MIT) permette di guidare su tutta la Terra in scala 1:1 e fa esattamente l'opzione A. Un TerrainBlock fisico da 1024 × 1024 punti a 2 m (2 km) viene ricentrato sotto l'auto ogni 256 m, anche a oltre 160 km/h. Ogni 15 km il mondo viene riportato verso l'origine. Oltre il blocco il suolo è fatto di tessere `.cdae` senza collisione fino all'orizzonte.

- **Come disegna il suolo.** Ha tre modi: blocco invisibile e tessere di mesh sopra (quello di default, perché ci mette le foto aeree), blocco disegnato come terreno vero (versione 1.2), e blocco disegnato con texture di dettaglio. Noi useremmo il secondo: i nostri materiali del terreno sono fissi e non serve cambiarli a ogni spostamento.
- **Come lo carica.** Un programma Python accanto al gioco scrive i `.ter` e le tessere e li passa al mod; il mod li applica con un budget di tempo per frame e mette le operazioni pesanti in frame dedicati.
- **Cosa ha risolto.** Erba che sparisce a ogni spostamento (rifatta nello stesso frame), il flash del motion blur quando il mondo si sposta, auto del traffico fuori dal blocco (rimesse sulla rete), la rete AI rifatta a finestre di 1,1 km.
- **Per noi.** Il loro programma genera il mondo dal vivo da dati online. Da noi la pipeline calcola tutto prima e il mod deve solo leggere file. Il codice è MIT: possiamo partire dal loro terreno mobile, dall'origine mobile e dal loro governatore dei frame, citando l'autore.

## Cosa insegna EarthNG

EarthNG (di Alezx311, licenza MIT) fa già lo streaming su scala di nazione: l'Ucraina intera sta in un pacchetto da 3 GB con 101 regioni, e dentro una regione si guida senza caricamenti. Ho letto il codice e le sue pagine di misure (BeamNG 0.39.4 e 0.40.2).

| Come lo fa | Cosa ne prendiamo |
| --- | --- |
| Livello base quasi vuoto, nessun TerrainBlock; suolo, strade, edifici come `ProceduralMesh` generate in Lua | l'unico modo provato di caricare anche il terreno a pezzi |
| Tessere vicine da 500 m (circa 1,4 km attorno all'auto), anello lontano fino a 4–5 km, orizzonte a passo di 100 m | la stessa struttura ad anelli, con il nostro sfondo come orizzonte |
| Dati in blocchi binari da 8 × 8 celle di 1 km, numeri interi in centimetri: circa 4 KB/km² in campagna, 15 KB/km² in città | un formato compatto per i nostri dati già calcolati |
| Ogni regione ha la sua origine, l'auto non va mai oltre circa 80 km | il Ticino intero in una sola regione |
| Ogni ProceduralMesh è collisione statica; ricalcolo della collisione 35–40 ms a Kyiv ogni 15–20 s; le mesh lontane vengono nascoste durante il ricalcolo, così non entrano nella collisione | lo stesso trucco, collisione solo vicino all'auto |
| Alberi come Forest: 2,4 µs per albero, ma ogni modifica costa circa 3 ms per specie, quindi code per specie; TSStatic 12 µs | le regole dello scheduler |
| La garbage collection di Lua fa pause di 300–420 ms con 250 MB di dati; una mesh da 28.000 triangoli ha bloccato il gioco | dati tenuti come byte, mesh piccole, un materiale per mesh |
| Traffico AI con una navigazione propria (4 auto AI in movimento a Kyiv) | si può, ma va rifatto per noi |

La differenza con noi: EarthNG genera tutto a gioco avviato da OSM e da un DEM grossolano, con una qualità generica. Noi abbiamo swissALTI3D a 0,5 m, la misurazione ufficiale e gli edifici 3D veri: la pipeline calcola tutto prima, e il gioco deve solo montare mesh già pronte. Il codice è MIT, quindi possiamo partire dal loro scheduler e dalla loro gestione della collisione citando l'autore.

Una prova veloce: il MapBuilder di EarthNG crea un pacchetto da un estratto OSM in qualche ora, e ha già un percorso per sostituire il DEM con un rilievo LiDAR (lo usa per l'Estonia). Con un pacchetto del Ticino michi potrebbe guidare in tutto il cantone già nella fase 0, a qualità EarthNG, e capire come si sente lo streaming prima che scriviamo codice.

## Architettura proposta

La scelta è l'opzione A: il terreno del gioco che segue l'auto, sul modello di BeamNG.Earth. Le altre due strade restano come riserva.

**Opzione A: un livello, il terreno del gioco che segue l'auto.**

1. **Terreno vicino.** Un TerrainBlock da 2048 × 2048 punti a 1,5 m (3 km di lato), con i materiali e l'erba di oggi. Quando l'auto si allontana di circa 375 m dal centro, il mod mette al suo posto il `.ter` centrato sulla nuova posizione: circa 90 ms secondo le misure di BeamNG.Earth, da verificare a 1,5 m. Con 1024 punti il blocco è di 1,5 km e lo scambio di circa 30 ms, ma più frequente. L'auto resta sempre ad almeno 1 km dal bordo.
2. **Suolo lontano.** Oltre il blocco, tessere di mesh senza collisione con gli stessi colori, sempre più rade con la distanza fino all'orizzonte: lo stesso lavoro di `backdrop.py` di oggi, ma a tessere che si spostano.
3. **Oggetti.** Strade, marciapiedi, muri, ponti e case sono le mesh che la pipeline fa già, tagliate in chunk da 500 m e salvate come `.cdae` pronti (1,9 ms l'uno). I chunk vicini hanno una collisione semplificata, quelli lontani nessuna. Alberi, pali e cartelli vanno come Forest. Segnaletica e usura diventano mesh invece di DecalRoad.
4. **Origine mobile.** Ogni circa 15 km il mondo e l'auto vengono spostati verso l'origine in un frame, così la precisione resta quella di oggi ovunque nel cantone.
5. **Traffico.** La rete AI della pipeline (`ai_roads.py`) entra nel gioco a finestre di qualche km con `map.reset`.

**Quanto grande il blocco.** Più è grande, più raramente si sposta, ma ogni spostamento blocca il gioco più a lungo. I tempi sono estrapolati in modo lineare dalle misure di BeamNG.Earth (circa 22 ns per punto con lo scambio del `.ter`, 40 ns con `importMaps`), più il ricalcolo dell'erba su tutto il blocco.

| Blocco a 1,5 m | Lato | Si sposta ogni (circa) | Blocco del gioco a ogni spostamento |
| --- | --- | --- | --- |
| 2048 × 2048 | 3,1 km | 375 m, cioè 11 s a 120 km/h | circa 0,1 s (misurato 92 ms) |
| 4096 × 4096 | 6,1 km | 1,5 km, cioè 45 s | circa 0,4–0,8 s |
| 8192 × 8192, come la mappa di oggi | 12,3 km | 3 km, cioè 90 s | circa 1,5–3 s |

Con il blocco grande come oggi il gioco si fermerebbe per 1,5–3 secondi ogni 3 km: si può fare, ma è un'interruzione, non uno scatto. Il file pesa 192 MB, quindi va preparato prima o scritto da un programma accanto al gioco (il Lua sarebbe troppo lento). La fase 0 prova tutte e tre le misure.

Il terreno di tutto il Ticino non si salva come `.ter` pronti per ogni posizione, perché sarebbero decine di GB. Si salvano tessere compatte di altezze e strati, e il mod compone il `.ter` della finestra nei frame liberi, prima che serva. Se il Lua del gioco è troppo lento per farlo, serve un piccolo programma accanto al gioco, come quello di BeamNG.Earth.

**Dettaglio dove serve.** Dettaglio pieno nei paesi e lungo le strade (la pipeline di oggi), dettaglio ridotto su pendii e boschi (suolo, alberi lontani, nessun arredo), solo suolo e roccia sopra il limite del bosco, tranne lungo le strade dei passi.

**Il Malcantone** è la prima zona e la prova: a tessere deve sembrare uguale al livello di oggi.

**Riserva 1: regioni collegate.** 20–25 livelli normali con il loro TerrainBlock e la loro origine, sovrapposti di 2 km. Al confine il mod salva l'auto, carica il livello vicino e la rimette nello stesso punto alla stessa velocità, dopo 1–4 minuti di caricamento. Stesso dettaglio di oggi, ma la guida non è continua. Serve se lo scambio del terreno non regge sul PC.

**Riserva 2: suolo a mesh, come EarthNG.** Tutto il suolo come mesh: nessuno scambio del terreno, ma niente materiali del terreno e niente GroundCover, quindi meno dettaglio fuori strada.

## Dettaglio ed estensione rispetto a oggi

Con l'opzione A il Malcantone a tessere può restare com'è oggi vicino all'auto: lo streaming cambia solo il suolo lontano e aggiunge piccoli scatti. Il resto del Ticino avrà la stessa base, perché i dati nazionali ci sono ovunque, ma non la stessa finitura: mancano le panoramiche, e un'area 48 volte più grande non si può rivedere a occhio.

### Estensione

|  | Oggi | Ticino a tessere |
| --- | --- | --- |
| Area guidabile | 58,6 km² dentro un quadrato di terreno di 151 km²; fuori solo sfondo senza collisione fino a 24 km | 2.812 km²: ovunque ci sia suolo si può guidare, anche fuori strada |
| Dettaglio pieno (case, arredo, muri, alberi veri) | tutta l'area giocabile | circa 900 km² (stima): paesi, campi, fasce lungo tutte le strade, strade dei passi |
| Dettaglio ridotto | — | boschi e pendii lontani dalle strade: suolo, alberi, nessun arredo |
| Solo suolo e roccia | — | sopra il limite del bosco, lontano dalle strade |
| Edifici | 12.792 | circa 150.000 (stima da contare con il GWR, circa 12 volte) |
| Alberi | 161.000 vicini + circa 530.000 lontani | decine di milioni, tutti misurati nel modello di superficie; vicini solo attorno all'auto |
| Strade | circa 215 km di rete | migliaia di km, inclusa l'A2 da Chiasso al Gottardo (circa 100 km) |
| Ai confini | Italia solo terreno e paesaggio | Italia e i cantoni vicini (Uri, Vallese, Grigioni) solo come sfondo: le strade che escono dal cantone finiscono al confine |

### Elemento per elemento

| Elemento | Malcantone oggi | Resto del Ticino | Con l'opzione A |
| --- | --- | --- | --- |
| Rilievo del terreno | swissALTI3D, griglia di 1,5 m, scavato sotto le strade | stessi dati ovunque | uguale entro 1,5 km dall'auto; oltre, mesh senza collisione più rada |
| Materiali e colori del suolo | strati del terreno del gioco dal rilievo ufficiale, colori misurati nell'ortofoto | stessi dati; il colore del sottobosco misurato nelle foto si riusa | uguali vicino; lontano colori sulle mesh |
| Erba e fiori | GroundCover del gioco fino a 120 m | uguale | uguale; forse raggio ridotto per contenere il costo di ogni spostamento |
| Strade, marciapiedi, cordoli | swissTLM3D + carreggiate del rilievo ufficiale | stessi dati | uguali, in chunk `.cdae`; collisione semplificata vicino |
| Segnaletica orizzontale | misurata nell'ortofoto da 10 cm; la Cantonale Magliaso–Pura anche nelle panoramiche | ortofoto da 10 cm su tutta la Svizzera, scaricata solo in fasce lungo le strade | uguale, ma come mesh e non DecalRoad |
| Usura, rappezzi, tombini | procedurali e dall'ortofoto | uguali | uguali, come mesh |
| Edifici e facciate | swissBUILDINGS3D LOD2 + GWR, facciate procedurali; tono della facciata misurato nelle foto dove c'è | stessi dati; tono solo da età e uso dell'edificio | uguali, in chunk; in città più oggetti da caricare |
| Chiese e campanili | regola generica per tipo + catalogo a mano dei siti | solo la regola generica; a mano solo i più noti | uguali |
| Muri | rilievo ufficiale + LiDAR; materiale e altezza controllati nelle panoramiche | rilievo e LiDAR ovunque; senza foto il materiale viene da una regola e torna il rischio di muri troppo alti | uguali |
| Guard rail | 11,7 km, dove le panoramiche li mostrano | nessuna fonte completa: OSM ne ha quasi nessuno; da regola, dal LiDAR o da Mapillary dove c'è | uguali |
| Lampioni, pali, panchine, idranti | panoramiche + regole nei paesi (GWR) | solo regole e OSM | uguali; luci accese solo vicino all'auto |
| Cartelli stradali | OSM + regole svizzere | uguale, qualità come l'OSM della zona | uguali |
| Alberi | ogni albero misurato, il modello più vicino alla sua altezza | stesso metodo ovunque | uguali, caricati per tessera come Forest |
| Siepi e arbusti | modello di superficie + foto aperte | modello sì, foto a macchia | uguali |
| Ponti | swissTLM3D, rivisti uno per uno | migliaia, solo controlli automatici | uguali |
| Gallerie | nessuna | molte: modulo nuovo; la galleria autostradale del Gottardo esclusa | il terreno ha già i buchi per gli imbocchi (strato 255 del `.ter`) |
| Ferrovia | FLP + binari SBB | linee del Gottardo e del Ceneri, FLP, Centovalli, da swissTLM3D | uguale |
| Laghi e fiumi | Ceresio, fiumi del rilievo | + Verbano, Ticino, Maggia | uguali; spostati con l'origine |
| Traffico AI | strade AI del gioco (con i problemi di #83) | uguale | lo stesso traffico del gioco, su una rete aggiunta a finestre |
| Cronoscalate, mappa grande, punti di partenza | 4 missioni, mappa del gioco | — | da rifare nel mod; le cronoscalate restano nel livello di oggi |
| Revisione a occhio | decine di thread su scalini, tetti volanti, denti nei muri, ponti | impossibile su 48 volte l'area: solo i controlli automatici di `check_level` e qualche zona campione | — |

### Cosa significa in pratica

- **Vicino all'auto** il dettaglio può essere quello di oggi: stesso terreno, erba, mesh e alberi.
- **Lontano**, oltre 1,5 km, il suolo è una mesh più semplice, come lo sfondo di oggi ma più vicino.
- **Nel resto del Ticino** le differenze vengono dai dati, non dallo streaming: niente foto per guard rail, muri e arredo, e niente revisione a mano. Gli errori corretti qui zona per zona torneranno in posti nuovi e li troveranno solo i controlli automatici.
- **Scatti:** un frame più lungo a ogni spostamento del terreno, da misurare.

Per cambiare il meno possibile la pipeline, ogni regione si può costruire come oggi, dentro un livello interno da 16 km con il suo `.ter`. Poi un passo finale nuovo taglia quel livello in tessere da 500 m: suolo dal `.ter`, mesh e oggetti divisi per tessera. Così i passi di oggi, che leggono tutti il `.ter`, restano come sono.

### Si può tenere lo stesso dettaglio anche nel resto del Ticino?

Con l'opzione A lo streaming non toglie dettaglio vicino all'auto. Restano due mancanze nei dati, e si possono ridurre:

| Cosa manca | Come recuperarla | Prezzo |
| --- | --- | --- |
| Le panoramiche | Mapillary e Panoramax dove ci sono, soprattutto sulle strade principali; la nuvola di punti LiDAR di swisstopo, che coglie guard rail, ringhiere, pali e l'altezza vera dei muri; l'ortofoto da 10 cm per i lampioni e le loro ombre | moduli nuovi e taratura; i dati salgono a qualche centinaio di GB; dove non c'è niente restano le regole |
| La revisione a occhio | più controlli automatici in `check_level`, render di confronto con le foto aperte, una revisione per regione come quelle fatte qui | tempo: il Malcantone ha richiesto settimane di thread, il Ticino ne richiederebbe molti mesi |

## Stime di dimensioni, memoria e tempi

Sono stime approssimative, ricavate dai numeri del Malcantone e scalate per area; la fase 2 (due regioni vere) le sostituisce con misure.

| Voce | Stima | Come la ricavo |
| --- | --- | --- |
| Area del Ticino | 2.812 km², riquadro circa 62 × 93 km | dato ufficiale; riquadro LV95 approssimativo |
| Regioni | 20–25 livelli da 268 km² di terreno (16,4 km a 2 m) | valli principali, sovrapposizione 2 km |
| Area a dettaglio pieno | circa 900 km² (paesi, campi, fasce lungo le strade) | ipotesi: un terzo del cantone; il resto è bosco e montagna |
| Livelli scompattati | circa 120 GB a dettaglio pieno + 30 GB per il resto = **circa 150 GB** | 135 MB/km² di oggi; circa 15 MB/km² per terreno e alberi lontani |
| Download | **circa 30 GB** in 20–25 zip sotto i 2 GB + uno zip di risorse comuni | rapporto zip di oggi 1,51 / 7,9; GitHub accetta file fino a 2 GB per release |
| RAM e VRAM nel gioco | come oggi (6–8 GB RAM, circa 6 GB VRAM) **solo con i chunk**; senza chunk una regione densa come il Luganese supererebbe i 15 GB del PC | oggi 6,7 GB per 58,6 km² tutti caricati |
| Caricamento di una regione | 1–4 min a ogni confine | oggi 230 s; 0.40 svuota la cache a ogni avvio; con i chunk il livello iniziale è più leggero |
| Dati grezzi da scaricare | **circa 100 GB** (DTM e DSM 0,5 m circa 35–40 GB ciascuno, edifici, ortofoto 2 m, TLM, AV) | circa 3.300 tessere da 1 km |
| Build | **100–170 ore** in tutto, 4–10 ore per regione | 3,5 h per 58,6 km²; le montagne costano meno, le città di più |
| Dove si builda | sul PC Linux (3 worker, 14 GB RAM) | i runner GitHub hanno 6 h di limite per job; dalla cloud swisstopo è bloccato |

Una build di tutto il Ticino per ogni versione non è sostenibile: le regioni si costruiscono e si rilasciano una per una, e una correzione nella pipeline si applica solo alle regioni toccate.

Le dimensioni in tabella valgono per livelli interi (riserva 1). Con l'opzione A si scaricano solo tessere compatte di altezze e strati, le mesh in `.cdae` e le liste di alberi e oggetti: a occhio 5–15 GB per tutto il Ticino, da misurare nel pilota. La RAM in gioco dipende dal raggio caricato attorno all'auto, non dall'area del cantone, quindi dovrebbe restare vicina a quella di oggi.

## Dati e licenze

Tutti i dati che la pipeline usa oggi coprono già tutto il Ticino, e le licenze sono compatibili con la CC BY-NC del mod, purché si citino le fonti.

| Dato | Copre il Ticino? | Licenza |
| --- | --- | --- |
| swissALTI3D, swissSURFACE3D, swissBUILDINGS3D, SWISSIMAGE, swissTLM3D, swissNAMES3D | sì, tutta la Svizzera | dati aperti swisstopo, uso libero con citazione della fonte (© swisstopo) |
| Misurazione ufficiale (MOpublic) da geodienste.ch | sì, tutto il cantone | aperta, citazione richiesta (già usata) |
| GWR (registro degli edifici) | sì, estratto del Ticino | pubblico UST |
| OpenStreetMap | sì | ODbL: citazione; i dati derivati restano ODbL, il livello come opera prodotta va bene |
| ESA WorldCover, Copernicus DEM | sì, anche l'Italia ai confini | CC BY 4.0 / licenza Copernicus, citazione |
| Foto Mapillary e Panoramax | a macchia, soprattutto sulle strade principali | CC BY-SA: solo come riferimento, mai nel livello |
| Foto stradali di servizi commerciali | — | escluso (condizioni d’uso) |

Dalla cloud swisstopo, Overpass e il registro UST sono bloccati: i download vanno sul PC o in un workflow GitHub, come oggi. I confini con l'Italia (Ponte Chiasso, Luino, Valle Vigezzo) servono come sfondo da Copernicus.

## Fasi di lavoro

La fase 0 decide se il progetto si fa e in quale forma, e costa poco: si prova il motore prima di toccare la pipeline. Le durate sono stime per una persona con Claude, non impegni.

*Diagram: Prima si prova il motore, poi si cresce regione per regione (fasi di lavoro · 5 fasi, 4 controlli)*

Fase 0 · Prove sul PC · 2–3 settimane · Il nostro terreno a 1,5 m che segue l'auto (scambio del .ter) sul PC, Windows e DX12 · Erba, chunk .cdae, origine mobile e traffico a 120 km/h: scatti e memoria\
Fase 1 · Pipeline a tessere · 3–5 settimane · Origine e area come parametri; tessere di altezze e strati; mesh in chunk .cdae · Mod Lua di streaming (base: codice MIT di BeamNG.Earth ed EarthNG)\
Fase 2 · Pilota Malcantone + Luganese · 3–4 settimane · Guida continua da Ponte Tresa a Lugano e su per il Vedeggio · Misure vere di FPS, RAM, VRAM, caricamento e dimensioni: sostituiscono le stime\
Fase 3 · Sottoceneri · 2–3 mesi · Mendrisiotto, Capriasca, Monte Ceneri; modulo gallerie e autostrada A2 · Dati del Sottoceneri pubblicati come pacchetto, sotto i 2 GB per file\
Fase 4 · Sopraceneri · 4–6 mesi · Bellinzonese, Locarnese, Gambarogno, Verzasca, Vallemaggia, Riviera, Leventina, Blenio · Passi del Gottardo, Lucomagno e Novena; sopra il bosco solo suolo e roccia\
scambio entro circa 100 ms, mai senza suolo sotto l'auto\
il Malcantone a tessere regge il confronto con il livello di oggi\
michi guida da Magliaso a Lugano e dà l'ok\
Sottoceneri rilasciato e provato

Ogni fase parte solo dopo il controllo scritto sotto la freccia. Il lavoro della v3.1 non viene toccato: la fase 1 parte da main dopo il rilascio della v3.1.

## Limiti onesti e rischi

- **Collide un solo TerrainBlock.** Il blocco deve sempre stare sotto l'auto; le auto del traffico lontane vanno rimesse sulla rete vicina (BeamNG.Earth lo fa).
- **Scatti a ogni spostamento del terreno.** Circa 30–90 ms di scambio più 15–30 ms per l'erba, ogni 5–20 secondi in velocità. BeamNG.Earth ci convive a 90–100 FPS di media; con il nostro dettaglio va misurato.
- **Collisione degli oggetti.** Ogni ricalcolo rifà tutto: gli oggetti con collisione vanno tenuti pochi, vicini e semplificati. Un muro non ancora caricato non ferma l'auto, quindi strade, muri lungo la strada e guard rail entrano per primi.
- **DecalRoad.** A ogni spostamento del terreno vengono ritagliate tutte: segnaletica e usura vanno trasformate in mesh.
- **Bordo del terreno.** Tra il blocco (1,5–3 km) e le mesh lontane si vede un confine se colori e altezze non combaciano.
- **Comporre il `.ter`.** Se il Lua del gioco non riesce a comporre il terreno della finestra nei frame liberi, serve un programma accanto al gioco, da installare.
- **Funzioni del gioco da rifare.** Mappa grande, punti di partenza e missioni non conoscono un mondo che si muove; le cronoscalate restano nel livello del Malcantone.
- **Gallerie.** Oggi la pipeline le salta. In Ticino sono tante; la galleria autostradale del Gottardo (17 km) non la farei, le altre richiedono un modulo nuovo (portali, volta, luci, buco nel terreno).
- **Qualità fuori dal Malcantone.** Niente panoramiche, niente correzioni a mano, monumenti solo generici.
- **Aggiornamenti del gioco.** Lo scambio del terreno non è documentato da BeamNG: una versione nuova può cambiarlo, e BeamNG.Earth lo ha visto succedere su altri dettagli.
- **Il PC.** 14 GB di RAM disponibili limitano la build a 3 worker; le città potrebbero richiedere di dividere i passi.

## Decisioni per michi

- [x] Opzione A (il terreno del gioco che segue l'auto) come strada principale: scelta da michi il 23.10.2026.
- [ ] Posso fare le prove della fase 0 sul PC: scambio del nostro terreno a 1,5 m, erba, oggetti `.cdae`, origine mobile, a 120 km/h?
- [ ] Va bene usare come base il codice MIT di BeamNG.Earth (e di EarthNG), citando gli autori?
- [ ] Dettaglio ridotto fuori da paesi e strade, e nessuna galleria lunga (Gottardo)?
- [ ] Ordine delle zone dopo il Malcantone: propongo Luganese e Vedeggio, poi il resto del Sottoceneri.
- [ ] Partire dalla fase 0 solo dopo il rilascio della v3.1, per non toccare il lavoro di integrazione in corso?

## Fonti

- [BeamNG: formato dei file del terreno (.ter)](https://docs.beamng.com/modding/levels/level_formats/terrain/)
- [BeamNG: classe TerrainBlock](https://docs.beamng.com/modding/levels/level_classes/terrainblock/)
- [Forum BeamNG: Double Precision Float (risposta di uno sviluppatore)](https://www.beamng.com/posts/1767831)
- [Forum BeamNG: BeamNG Mapping Tools ("BeamNG supporta un solo terreno")](https://beamng.com/posts/1935626/)
- [Forum BeamNG: mappa Romania 1:1 (terreni multipli, terreno a mesh)](https://beamng.com/posts/1926484/)
- [BeamMP: snippet Lua (createObject TSStatic a gioco avviato)](https://docs.beammp.com/beamng/snippets)
- Pipeline del repository: `beamng/pipeline/config.py`, `area.py`, `backdrop.py`, `network.py`, `download_*.py`; numeri della v3.0.40 da `RELEASE_v3.0.40.md` e `beamng/verifica/v3.0.40/ingame_test_report.md`
- [EarthNG (Alezx311, MIT)](https://github.com/Alezx311/earthng): `docs/PERFORMANCE.md`, `docs/NATIVE_MODS.md`, `docs/RELEASE_CHECK.md`, `mod/lua/ge/extensions/e2r/native.lua`, letti il 23.10.2026
- [BeamNG.Earth (TecnaGamer, MIT)](https://github.com/TecnaGamer/BeamNG.Earth): `docs/ARCHITECTURE.md` (prove sul TerrainBlock e sugli oggetti), `docs/research/2026-10-12-engine-limits-and-worldgen.md` (scambio del `.ter`, §7), `docs/research/2026-10-10-origin-distance.md` (precisione e origine mobile), `lua/ge/extensions/beamngEarth/terrain.lua`, `follow.lua`, `rebase.lua`, `groundcover.lua`, `navgraph.lua`, letti il 23.10.2026
- [BeamNGpy, issue #319](https://github.com/BeamNG/BeamNGpy/issues/319): l'importatore di terreno di BeamNG.tech modifica il terreno in memoria con `tb:updateGrid`
