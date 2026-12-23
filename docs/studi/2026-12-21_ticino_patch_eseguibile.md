# Ticino fluido: patch dell’eseguibile e alternative

*Studio del 2026-12-21, copiato dal documento di progetto.*
## In breve

Le patch che esistono già (codice MIT di BeamNG.Earth: terfast e dtsmooth, già portate su Windows) tolgono circa 15-25 ms allo scatto del terreno e la corsa accelerata dopo ogni scatto, ma non lo eliminano: da \~115 ms si scende a \~90-100 ms. Il grosso (\~80 ms) è il motore che, al primo disegno del nuovo TerrainBlock, ricostruisce le texture dei materiali del terreno, e nessuno ha ancora una patch Windows per quello.

Raccomandazione: prima un giro di diagnosi sul PC senza patch (1 ora) per capire quale parte degli 80 ms è la mappa colori di base e quale il resto; poi terfast + dtsmooth come opzione del launcher, spenta di default; solo dopo, e solo se la diagnosi lo giustifica, una patch nuova (texkeep per Windows o la cottura della mappa di base fuori dal frame). Lo scatto si può dimezzare anche senza patch con una finestra di terreno più piccola (512), da provare nello stesso giro.

I \~450 frame da 50-100 ms per volo (alberi e case lontani) non si risolvono patchando l’eseguibile in modo ragionevole: restano al thread che lavora sul Lua.

Attenzione: patchare l’eseguibile va contro il §4.2 della EULA di BeamNG (divieto di reverse engineering e disassemblaggio). Dettagli più sotto.

## Dove va il tempo oggi

Misure del 21.12 sul PC (0.41.0, base ticino-all-cdae, 2560x1440 Ultra, volo Manno nord 33 m/s): 83 fps medi, uno scatto ogni \~768 m e \~450 frame da 50-100 ms per volo.

| Parte | Tempo | Chi lo fa | Cosa sappiamo |
| --- | --- | --- | --- |
| Lavoro Lua dello swap (posizione, terrainFile, postApply) | \~30 ms | nostro codice + `TerrainBlock::setFile` | Dentro c’è la scansione delle celle che terfast accelera |
| Primo disegno del nuovo TerrainBlock | \~80 ms | motore, nel Render | Spegnere le ombre del terreno sposta il costo da RenderShadows a Render: è il primo uso dei dati GPU, non le ombre |
| Mappa colori di base nuova a ogni swap | parte degli 80 ms | motore | Ogni swap scrive un nuovo `temp/art/terrainMaterialCache/<hash>.dds`: il motore cuoce la nostra PNG in una DDS dentro il frame |
| Alberi e case lontani aggiunti alla scena | \~450 frame da 50-100 ms | motore (aggiunta TSStatic/Forest, registro GpuCull) | Thread “Far girare il Ticino senza lag” |

Il costo dello swap cresce con l’area della finestra: 2048 dava 226-254 ms, 1024 dà 107-122 ms. Su BeamNG.Earth lo stesso swap costa \~33 ms perché il loro TerrainBlock è solo fisica (non viene disegnato) e il terreno visibile sono mesh.

## Patch possibili dell’eseguibile

Tutte si applicano come fa BeamNG.Earth su Windows: un programma esterno apre il gioco in esecuzione (OpenProcess, WriteProcessMemory), trova la funzione dalle sue istruzioni e non da un indirizzo fisso, e se non la trova esattamente una volta non tocca niente. Nessun file del gioco cambia su disco.

| Patch | Cosa fa | Guadagno stimato | Lavoro | Rischio |
| --- | --- | --- | --- | --- |
| terfast (Earth, MIT, già su Windows) | Scansione delle celle del terreno allo swap senza divisioni, risultato identico bit per bit | -10/-20 ms allo swap (Earth su Windows: chiamata 53 → 31 ms) | 1-2 giorni: port in C# nel launcher + verifica sulla 0.41.0 | Basso: si spegne da sola se la funzione è cambiata |
| dtsmooth (Earth, MIT, già su Windows) | Dopo uno scatto il gioco non accelera per recuperare il tempo perso (oggi fino a 1.4-1.5x per mezzo secondo) | 0 ms, ma la guida sembra più fluida: velocità di gioco p95 1.23 → 1.11 | Insieme a terfast | Basso |
| texkeep per Windows (nuova) | Tiene le texture dei materiali del terreno che non cambiano invece di ricrearle a ogni swap | -10/-40 ms (Earth su Linux: Render dopo lo swap 21.6 → 13 ms; da noi la mappa di base cambia sempre e va comunque rifatta) | 3-7 giorni, esito incerto: Earth non l’ha portata su Windows perché serve una DLL dentro il gioco e il gestore texture DX12 va studiato | Medio: tocca i lock del motore, un errore fa crashare |
| Cottura asincrona della mappa di base / upload GPU in un thread a parte (nuova) | Sposta fuori dal frame il lavoro degli 80 ms | Fino a -60/-80 ms, se la diagnosi conferma dove sono | Settimane, senza simboli su Windows (si può studiare sull’eseguibile Linux del PC principale, che ha i nomi delle funzioni) | Alto: thread e device grafico, crash difficili da riprodurre, da rifare a ogni aggiornamento |
| Aggiunta oggetti alla scena / registro GpuCull incrementale (nuova) | Rende più economico aggiungere alberi e case | Sconosciuto | Settimane | Alto. Sconsigliata: il Lua a piccoli lotti dell’altro thread arriva prima |
| Shader/PSO DX12 | Compilazione al primo uso di un materiale | - | Non serve una patch: si pre-scalda disegnando ogni materiale una volta al caricamento (come warmup.lua) | - |

## Alternative senza patch

| Idea | Guadagno stimato | Costo visivo | Lavoro |
| --- | --- | --- | --- |
| Finestra di terreno 512 invece di 1024 | Scatto \~55-60 ms ogni \~384 m invece di \~115 ms ogni \~768 m (stima: il costo finora è sceso in proporzione all’area) | Il terreno vero arriva a \~384 m dall’auto, oltre c’è il terreno lontano: il bordo può vedersi | 1 giorno + prova sul PC |
| Mappa di base già cotta (DDS con mipmap scritta dall’helper) invece della PNG | Toglie la cottura dal frame, se è quella a pesare | Nessuno | 1-2 giorni, prima va provato che il motore la accetti senza ricuocerla |
| Mappa di base su una griglia più larga, cambiata meno spesso dello swap | Una cottura ogni 2-3 swap | Nessuno se allineata bene | 2 giorni |
| TerrainBlock solo fisica, terreno visibile come mesh (come BeamNG.Earth) | Swap a \~30 ms | Alto: si perde lo shader del terreno (strati, dettagli, macro) vicino all’auto | Settimane. Contro la regola “nessuna perdita visiva” |
| Secondo TerrainBlock pre-caricato invisibile e scambio | - | - | Escluso: BeamNG.Earth ha visto l’auto cadere attraverso il terreno appena esiste un secondo blocco, anche a 5 km |
| Pre-scaldare i materiali di alberi e case lontani al caricamento | Meno frame lenti al primo incontro | Nessuno | Lavoro dell’altro thread, da segnalargli |

## Rischi

**Condizioni d’uso.** La EULA di BeamNG, §4.2, vieta di “reverse engineer, merge, translate, disassemble or decompile the Software” e dice che solo il modding dei file di contenuto non è reverse engineering; il §3.3 esclude la modifica del codice. Una patch in memoria richiede di studiare il codice macchina, quindi è fuori da quanto permesso. BeamNG può in teoria revocare la licenza; in pratica il rischio più probabile è una richiesta di togliere la funzione o problemi con il repository delle mod. BeamNG.Earth lo fa pubblicamente da novembre. Per questo: solo opzione del launcher, spenta di default, con un avviso chiaro, mai dentro lo zip della mod.

**Aggiornamenti di BeamNG.** Ogni aggiornamento può cambiare le funzioni. La 0.40.6 ha spento terfast e texkeep a tutti i giocatori Linux di Earth spostando una tabella di 0x20 byte. Con la ricerca per istruzioni la patch si spegne da sola e il gioco resta originale; serve però che dopo ogni aggiornamento qualcuno rigeneri le firme sul PC (dal cloud non posso scaricare l’eseguibile). Earth dichiara la 0.41.0 “caricata e controllata”, ma la guida non è ancora provata e non dice se le firme Windows combaciano.

**Antivirus.** Scrivere nella memoria di un altro processo è il comportamento tipico dei malware. Nei test di Earth Defender non ha segnalato niente, ma girava Python, non un .exe non firmato. Il nostro launcher non è firmato: possibili avvisi di SmartScreen o euristiche. Rimedi: modulo separato e opzionale, firma del codice (certificato a pagamento) e invio a Microsoft per l’analisi.

**Stabilità.** Una patch sbagliata fa crashare il gioco; un riavvio senza patch lo sistema. I report di crash di un gioco patchato vanno segnalati come tali, per non mandare a BeamNG errori non loro.

## Piano a fasi

1. **Fase 0, diagnosi sul PC senza patch (\~1 ora di turno, audio e vibrazione spenti, pulizia alla fine).** Stesso volo, varianti: mappa di base che non cambia allo swap (colori sbagliati, solo per misurare), stesso .ter ricaricato sul posto, finestra 512. Dice quanti degli 80 ms sono la mappa di base, quanti il resto del terreno, e quanto vale la finestra piccola. Nello stesso turno: copia in sola lettura di `BeamNG.drive.x64.exe` nel cloud per controllare se le firme Windows di terfast e dtsmooth trovano le funzioni nella 0.41.0.
2. **Fase 1, senza patch (1-3 giorni).** In base alla fase 0: finestra 512 e/o mappa di base già cotta in DDS. Stima: scatto da \~115 a \~50-60 ms.
3. **Fase 2, terfast + dtsmooth come opzione “Ticino turbo” del launcher (1-2 giorni + prova sul PC).** Spenta di default, avviso sulla EULA, file di stato in `temp/`, si spegne da sola se la versione del gioco non combacia e fuori dal livello Ticino. Crediti a BeamNG.Earth in THIRD\_PARTY.md. Stima: altri -10/-20 ms e niente corsa accelerata dopo gli scatti.
4. **Fase 3, solo se serve ancora (da decidere dopo la fase 2).** texkeep per Windows (3-7 giorni, esito incerto) o cottura asincrona (settimane). Non la consiglio prima di avere le misure delle fasi 0-2.

Coordinamento: il thread “Far girare il Ticino senza lag” lavora sui frame da 50-100 ms nel Lua. Io tocco solo lo swap del terreno (stream.lua, apply e mappa di base) e il launcher; prima di cambiare stream.lua glielo dico, e gli passo l’idea del pre-riscaldamento dei materiali lontani.

## Fonti

- [EULA di BeamNG.drive](https://beamng.com/game/support/policies/eula/) (§3.3, §4.2)
- [BeamNG.Earth](https://github.com/TecnaGamer/BeamNG.Earth) 1.11.5 beta: tools/gcpatch/README.md (terfast, texkeep, dtsmooth, patch Windows e test Defender), docs/ARCHITECTURE.md (TerrainBlock solo fisica, secondo blocco), CHANGELOG.md (stato sulla 0.41.0)
- Misure del PC: CLAUDE.md del branch ticino, giri del 21.12

## Esito (aggiunto il 2026-12-21 sera)

- Fase 0 fatta sul PC principale (BeamNG 0.41.0.0 build 332972): cambiare la mappa di base allo swap costa quasi
  niente; il `setField` + `postApply` del .ter costa 35 ms (finestra 1024) / 113 ms (2048); in volo 29 ms di Lua più
  ~110 ms nel frame dopo (con il salto della mappa di base: 260 ms, di cui RenderShadows 217).
- Il grosso è disegnare il blocco nel suo NUOVO posto (render e ombre): nessuna patch nota lo toglie. terfast farebbe
  risparmiare al massimo 10-15 ms, texkeep niente.
- La finestra 512 non si può provare: la finestra deve essere almeno 4 tile di cella (1024 = 4 x 256). (Dal
  2026-12-23 si può: `level.window` 512, vedi docs/lezioni/ticino.md.)
- michi ha scelto "Fermarsi qui": studio chiuso, nessuna patch dell'eseguibile.
