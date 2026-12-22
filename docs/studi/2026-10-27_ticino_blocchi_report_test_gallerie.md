# Ticino a blocchi: report dei test e del modulo gallerie

*Studio del 2026-10-27, copiato dal documento di progetto.*
## In breve

Il livello `ticino` carica e si guida sul portatile più debole (iGPU 512 MB) senza crash e senza cadere. In undici giri automatici sono stati trovati e corretti: la decodifica delle collisioni, le cadute nei salti, due crash del grafo AI del gioco, i difetti della galleria, una strada AI che portava le auto giù da un muro sopra Magliaso e 17 lampioni dentro la carreggiata. Nell'ultimo giro l'auto ha guidato 3,7 km attraverso 6 spostamenti della finestra senza cadere. Lo zip con le ultime correzioni (lampioni e percorso, commit cd2a4e1) è pronto nella release bozza `ticino-test`, ma non è ancora stato provato: su tua richiesta il portatile non avvia più niente.

Per ora il contenuto è la mappa del Malcantone v3.1.1 tagliata a blocchi, non ancora tutto il Ticino. Lo streaming, cioè la finestra di terreno che segue l'auto, le celle di collisione e i tile lontani, è pronto per crescere. Ciò che manca per tutto il Ticino sono i dati e la costruzione dei blocchi oltre il Malcantone (sezione "Problemi aperti").

- **Funziona:** caricamento in circa 48 s, streaming del terreno, collisioni a celle (0 errori), salti lontani, galleria del Vallone d'Agno.
- **Corretto in questi giri:** decodifica delle celle, auto a z 0,5 dopo un salto, nodi AI a quota 0, nomi doppi delle celle, scatti di 2 s del `map.reset()`, volta della galleria scoperta e portale sospeso.
- **Resta:** circa 10 fps sull'iGPU, errori di `core_trafficSignals`, il limite dei 8192 materiali bindless e l'AI che esce di strada a Pura (un difetto della mappa già noto).

## Come funziona lo streaming

Il gioco tiene un solo TerrainBlock di 2048 × 2048 campioni (3 km di lato) che segue l'auto. Gli oggetti e le collisioni arrivano a pezzi attorno all'auto, con un budget di millisecondi per frame. Il disegno è preso in parte da BeamNG.Earth (licenza MIT, citato nel codice).

1. **Blocchi su disco.** `blocks.py` taglia il livello in blocchi di terreno di 1280 campioni (1920 m) con le altezze e i layer, più le mappe di colore e i tile degli oggetti da 384 m.
2. **Finestra del terreno.** La finestra si sposta di tile interi da 384 m, così l'auto resta sempre ad almeno 1152 m dal bordo. Il prossimo `.ter` viene scritto in `/temp/ticino/` riga per riga, 4 ms per frame, e poi scambiato in un solo frame: lo scambio costa 0,16-0,2 s.
3. **Oggetti.** I TSStatic e le luci dei tile vicini entrano in coda con 3 ms per frame. I tile lontani (terreno semplificato) entrano con 2 ms per frame, pochi alla volta. Prima arrivavano tutti insieme: 7,8 s al primo salto.
4. **Collisioni a celle.** Prima ogni cambio di tile ricostruiva tutta la collisione statica (7,12 M triangoli, 3,4 s di blocco). Ora la collisione è fatta di celle da 128 m, file `col/c_i_j.bin` (formato TCC1), caricate come ProceduralMesh in pezzi da 1200 triangoli, 4 ms per frame, solo attorno all'auto. Strade, marciapiedi, isole, binari e ponti restano esatti. La skin delle scarpate scende al 7 %, case e vegetazione al 40 %, muri e oggetti al 70 %. La grafica non cambia: le celle sono invisibili.
5. **Salti.** Uno spawn, un teletrasporto o un'auto oltre la finestra mette il gioco in pausa, prepara finestra, oggetti e celle vicine e poi riparte.
6. **AI.** Le strade AI restano DecalRoad suddivise, come nella mappa del Malcantone. Il gioco prende le quote dei loro nodi dal terreno, che esiste solo nella finestra: lontano dall'auto i nodi sono a quota 0. A ogni salto, con il gioco in pausa, `stream.lua` rilegge la mappa AI (1,8-2,5 s, nascosti nella pausa) e tutti i nodi vicini prendono la quota giusta. Le strade senza suddivisioni facevano crashare il caricamento (giri 5-6) e l'AI guidava peggio (giro 7).

## Test sul portatile

Undici giri automatici su il portatile (BeamNG 0.40.1, iGPU con 512 MB) via Remote Control, ognuno con `autotest.lua`. Ogni giro fa: caricamento, test di ricarica, guida (prima un percorso fisso, poi l'AI), salti lontani e viste della galleria. Ogni giro ha trovato un difetto, corretto prima del successivo. Valori fissi in tutti i giri: caricamento circa 48 s, picco RAM 9,5-9,9 GB privati, circa 10 fps, nessun crash, nessun "Out of VRAM". Uno spostamento della finestra costa circa 0,3 s di lavoro sui file distribuito su 50-60 frame, uno scambio di circa 0,32 s e un frame peggiore di 110-160 ms.

| Giro | Commit | Cosa è andato | Difetto trovato | Correzione |
| --- | --- | --- | --- | --- |
| 11 | a2e70e2 | l'auto resta sulla cantonale sopra Magliaso; 2,3 km di percorso passando per Pura, poi 1,4 km di AI fino a 70 km/h; 6 spostamenti della finestra (frame peggiore 108-160 ms), nessuna caduta | un lampione 2,2 m dentro la cantonale a nord di Pura (l'auto lo urta e resta ferma 40 s); il percorso entra in un vicolo cieco e torna indietro, e l'auto non sa fare inversione | i 17 lampioni dentro una strada AI spostati fuori (15) o tolti (2); percorso senza vicoli ciechi, 19,6 km |
| 10 | 1e0ce1c | carica, salti ok | l'auto cade di nuovo allo stesso punto (684,-1040), anche a 3-7 m/s: la strada AI della cantonale corre sul bordo, e la sua larghezza copre una corsia 1,2-1,6 m più in basso | nuovo passo ai\_lanes: le strade AI si spostano lontano dai salti (9 strade, al massimo 3,2 m) |
| 9 | bbe207f | carica, salti, celle e galleria ok: la galleria è finita | il percorso parte dentro la rotonda, l'auto resta indietro sui tempi, poi accelera e si ribalta a 684,-1040 | partenza sulla cantonale, al massimo 40 km/h e più piano in curva |
| 8 | c402ee6 | carica in 48,7 s, salti ok, mappa AI riletta a ogni salto (tutti i nodi vicini con la quota giusta), fessure del portale S chiuse | la lastra davanti al portale S sporge 1-1,5 m sul pendio verso il lago; l'AI in modalità `span` imbocca una stradina ripida a nord della partenza, slitta e gira in tondo (873 m, mai uscita dalla prima finestra) | bordi della lastra chiusi fino al terreno; il test guida prima il percorso fisso di 16,8 km, poi l'AI |
| 7 | f16f555 | nessun crash (47,9 s) | grafo AI dai punti di controllo: i nodi lontani restano a quota 0 lo stesso e l'AI fa solo 762 m | strade AI di nuovo suddivise come nella mappa; `map.reset()` solo ai salti, a gioco in pausa; lastra davanti ai portali |
| 6 | bfb41ec | — | stesso crash: il gioco 0.40.1 non legge lo `speedLimit` delle DecalRoad dalla scena | larghezza propria per ogni strada AI (+2 µm) |
| 5 | cc93a9c | — | crash al caricamento in `map.lua` (riga 459): le due metà a senso unico attorno alle isole spartitraffico hanno archi identici senza `lanes` | limite proprio per strada; emulatore `aimap_check.py` del grafo del gioco |
| 4 | 077981e | collisioni ok, nessun nome doppio, galleria coperta | `map.reset()` blocca il gioco 1,9-2,5 s a ogni spostamento della finestra; fessura sotto il portale S; 5465 errori di `core_trafficSignals` | strade AI senza suddivisioni (poi annullato), muri di testata con i piedi nel terreno |
| 3 | de3a976 | celle ok (0 errori, 1,7 M triangoli), nessuna caduta nei salti, auto sul pavimento della galleria | 14-19 mila dei 20 810 nodi AI a quota 0; 56 nomi doppi di celle rifatte a metà; screenshot spostati di una posa; volta della galleria scoperta | lettura del grafo dopo lo scambio (poi tolta); pezzi delle celle a metà cancellati; attesa di 2 s dopo ogni foto; collinetta sopra il tubo |
| 2 | 0424c1b | l'AI guida (2,3 km in 14 min) | ogni pezzo di collisione fallisce (`__add` su un array ffi); i salti mettono l'auto a z 0,5 | array letto per indice, provato in luajit su celle vere; auto posata su terreno o raggio |
| 1 | — | nessun crash | auto caduta nel test di ricarica; decodifica di una cella fallita 10 volte | fisica in pausa durante i salti; pezzo copiato in un buffer ffi |

Altri numeri misurati: lo scambio della finestra costa 0,16-0,2 s; un viaggio veloce in una zona mai vista costa circa 40 s, quasi tutto per la conversione COLLADA di 551 shape, una sola volta. L'AI è uscita di strada due volte a Pura (250-290, -890), dove c'è il lampione e il salto di 4 m del grafo AI già noti dal video col piano. È un difetto della mappa, non dello streaming.

## Modulo gallerie

Il modulo gallerie (`beamng/pipeline/tunnels.py`, finish step `tunnels`) costruisce ogni galleria swissTLM3D che tocca una strada o un binario del livello. Nel Malcantone è una sola: la galleria FLP del Vallone d'Agno, 60 m, da (2064, -54) a (2091, 0). L'auto ci sta dentro sul pavimento (giro 3).

- **Dati:** `tunnels_ref.yml` scarica le linee di galleria di tutto il Ticino (436 linee, 346 km) in `beamng/ticino/dati/tunnels_tlm.json.gz`. Le altre del Malcantone sono in Italia o fuori dalla rete: Crespera non ha binari vicino.
- **Portali:** un portale è attivo se c'è una strada o un binario. Le rotaie sono larghe 7 cm, quindi si prende la mediana dei funghi delle rotaie entro 2,5 m.
- **Tubo:** guscio esterno e interno con pareti dritte e volta, pavimento in ballast (o asfalto per le strade), muri di testata ai due portali. Una piastra di pavimento copre il tratto sotto la testata.
- **Buchi nel terreno:** layer 255 (niente render, niente collisione) lungo il tubo. Il passo va dopo tutti gli altri che leggono i layer, perché una tabella indicizzata per layer si rompe sul 255.
- **Taglio delle mesh:** strade, cortili e altri pezzi dentro il volume del tubo vengono tagliati, quelli sopra restano. Prima un cortile della skin stava dentro la galleria come un grande foglio grigio. Il taglio legge solo le shape vicine: 12 s invece di 76.
- **Collinetta:** il DTM ha i tagli d'imbocco che entrano 4-8 m nel tubo, e sul lato lago il pendio scende sotto il guscio per tutta la galleria. `mound` alza il terreno sopra il tubo (almeno 0,5 m sopra il guscio, poi scende 1:1 per 8 m) solo dal portale swissTLM3D verso l'interno, perché alzarlo fino alla testata creava punte sul binario. Punti del guscio scoperti: da 38 a 0; buchi: da 100 a 27; vertici alzati: 116.
- **Piedi delle testate e lastra:** nel giro 4 la testata S restava sospesa sul lato lago; ora ogni lato scende 0,4 m sotto il terreno più basso del suo bordo. Nel giro 7 si vedeva il lago da due fessure ai piedi dei piedritti: una lastra di 1,6 m davanti a ogni portale le ha chiuse (giro 8). Sul lato lago la lastra sporgeva sul pendio: i suoi bordi ora scendono fino al terreno (render ok, da vedere nel giro 9).

Per il Ticino intero lo stesso passo si applica a ogni blocco: le 436 linee sono già nel repo, e le gallerie lunghe (Gottardo, Ceneri) avranno bisogno di una luce interna e di uno sfondo, che oggi il modulo non fa.

## Problemi aperti e cosa serve per tutto il Ticino

Nel Malcantone a blocchi restano quattro problemi. Nessuno fa cadere l'auto o crashare il gioco.

- **Errori `core_trafficSignals` "Map node could not be set"** (4857 nel giro 7, 6553 nel giro 8). Vengono dai nodi AI a quota 0 fuori dalla finestra e da ogni rilettura della mappa. Non fermano niente; per toglierli servirà un grafo AI a finestra (vedi sotto).
- **Material cbv array exhausted (8192 slot)** dopo circa 113 s: il limite bindless di 0.40 (lo stesso dell'issue #85). Con più zone peggiora: serve scaricare i materiali dei tile lontani o unirli.
- **Circa 10 fps sull'iGPU** del portatile: atteso su quella macchina. Sul PC principale non è ancora misurato col livello `ticino`.
- **Strade AI e lampioni:** il nuovo passo `ai_lanes` sposta 9 strade AI lontano dai salti verso strade più basse e porta fuori dalla carreggiata 17 lampioni, tra cui quello già noto a Pura (287, -892). Le altre cause note dell'AI fuori strada a Pura sono da verificare in gioco con lo zip nuovo.
- **Nodi AI a quota 0 tra un salto e l'altro:** mentre si guida, solo i nodi della finestra hanno la quota giusta. L'AI vicina all'auto guida bene; il traffico lontano no. La rilettura durante la guida bloccava il gioco 2 s, quindi si fa solo ai salti.

Per passare dal Malcantone a tutto il Ticino (62 × 93 km) servono:

1. **Costruzione a blocchi.** Oggi `blocks.py` taglia un livello già costruito. Per il Ticino la pipeline deve costruire zona per zona, sul disco da 6 TB del PC Linux.
2. **Dati di tutto il cantone.** swissALTI3D, swissTLM3D, swissBUILDINGS3D, i rilievi ufficiali e le ortofoto, scaricati da workflow o dal PC, perché dal cloud swisstopo è bloccato. Le gallerie ci sono già.
3. **Origine mobile** ogni circa 15 km: inutile nel Malcantone (12 km), necessaria oltre.
4. **Bosco a streaming.** Oggi 840 mila alberi sono un unico oggetto Forest.
5. **Grafo AI a finestra** e una protezione per il traffico; poi spawn, mappa grande e prove a tempo per zona.
6. **`.cdae` già nello zip**, per non pagare i 40 s di conversione COLLADA a ogni zona nuova.
7. **Gallerie lunghe** (Ceneri, Gottardo, autostrada): luce dentro e un fondo per l'uscita.

## Dove trovare tutto

Tutto è sul branch `claude/project-thread-n0o5te`, nella PR #101 (ancora bozza: niente merge senza il tuo ok). Ogni errore e tentativo fallito è scritto in `CLAUDE.md`, nelle sezioni "Ticino a blocchi" e "Tunnels".

| File | Cosa contiene |
| --- | --- |
| `beamng/ticino/blocks.py` | taglia il livello in blocchi, tile e scena |
| `beamng/ticino/collision.py` | celle di collisione da 128 m (TCC1), semplificazione per gruppo |
| `beamng/ticino/mod/lua/ge/extensions/ticino/stream.lua` | finestra del terreno, salti, budget per frame, `ticino_perf.csv` |
| `beamng/ticino/mod/lua/ge/extensions/ticino/objects.lua` | tile degli oggetti, tile lontani, celle ProceduralMesh |
| `beamng/ticino/mod/lua/ge/extensions/ticino/terwin.lua` | scrittura del `.ter` e delle mappe di colore della finestra |
| `beamng/ticino/tests/game/autotest.lua` | il test automatico dei giri sul portatile |
| `beamng/pipeline/tunnels.py` | modulo gallerie: tubo, portali, buchi, collinetta |
| `beamng/ticino/dati/tunnels_tlm.json.gz` | le 436 gallerie swissTLM3D del Ticino |
| `.github/workflows/ticino_test.yml` | taglia e impacchetta lo zip di test (release bozza `ticino-test`) |

| Commit | Cosa |
| --- | --- |
| cc93a9c | strade AI senza subdivisions, testate fino al terreno |
| 077981e | celle a metà cancellate, collinetta e piastra della galleria |
| b1fa175 | texture dei paletti 16 × 512 (il gioco rifiutava 16 × 448) |
| de3a976 | decodifica delle celle per indice, salti a terra, viste della galleria |
| 0424c1b | correzioni del giro 1 |
| d3f87b3 | primo modulo gallerie |
| bb78da7 | celle di collisione come ProceduralMesh |
