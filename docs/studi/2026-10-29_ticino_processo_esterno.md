# Streaming del Ticino con un processo esterno: piano

*Studio del 2026-10-29, copiato dal documento di progetto.*
## In breve

- **Sì, un processo esterno (Python o .exe) può aiutare, ma solo per metà del lavoro.** Può preparare i *dati* su altri core e in anticipo: leggere e decomprimere i blocchi, comporre il file `.ter` della finestra 2048², fare la mappa colore, ordinare gli oggetti, preparare i buffer delle collisioni.
- **Non può creare niente dentro il gioco.** TerrainBlock (`terrainFile` + `postApply`), TSStatic, Forest, ProceduralMesh, `reloadCollision`, GroundCover e la mappa dell'IA si fanno solo nel thread principale di BeamNG, dove gira il Lua del mod. Nessun programma esterno può scavalcarlo: non c'è un'API per mettere oggetti nella scena da fuori, e BeamNGpy fa eseguire comunque ogni comando a quel Lua.
- **Quindi il salto non sparisce, si accorcia.** Stima (da misurare): dal 30 al 60 % del tempo del primo salto se oggi la parte grossa è comporre la finestra; quasi niente se la parte grossa sono oggetti, foresta, collisioni e mappa IA.
- **Raccomandazione:** prima una misura di 30 minuti al PC per sapere dove va il tempo. Poi le correzioni interne (salto spezzato su più frame con una schermata di caricamento, finestre di partenza già pronte nello zip), che servono a tutti. L'helper esterno solo come prova, e solo per te: un mod sul repository di BeamNG non può contenere un .exe, quindi il mod deve funzionare anche senza.

## Cosa succede oggi al primo salto

In `stream.lua`, `jump()` mette il gioco in pausa e fa tutto in una sola chiamata, senza limite di tempo, nel thread del gioco (per questo vedi un core al 100 %):

1. **Finestra del terreno** (`makeJob` + `runJob(job, nil)`): legge fino a 16 blocchi da 4,9 MB (decompressi dallo zip, se non sono file sciolti), compone il `.ter` 2048² (12 MB) riga per riga, poi la mappa colore combinata con un ciclo Lua *per pixel* e il PNG con il CRC calcolato byte per byte in Lua.
2. **Applicazione** (`apply`): `terrainFile` + `postApply`, ripack delle texture del terreno, GroundCover. Sugli spostamenti misurato circa 0,2 s.
3. **Oggetti** (`objects.step(clock, nil)`): tutti i TSStatic della coda in un colpo; la prima comparsa di shape grandi costa 60-375 ms l'una.
4. **Collisioni** (`updateCols` + `stepCols(nil)`): tutte le celle ProceduralMesh vicine, poi `reloadCollision`.
5. **Foresta**: fino a 3 s (`FOREST_JUMP_MS`).
6. **Mappa IA** (`map.reset`): 1,9-2,5 s misurati sul portatile.

Attenzione: "lento" e "bloccato" sono due cose diverse. Se il gioco riparte dopo 10-30 s è lentezza, e il piano qui sotto la riduce. Se non riparte mai è un bug (un ciclo che non finisce, memoria finita, un oggetto che blocca il motore), e un processo esterno non lo risolve. Il primo passo serve anche a capire quale dei due casi è.

## Cosa può fare un processo esterno, passo per passo

| Passo | Dove deve girare | Un helper esterno aiuta? | Guadagno stimato |
| --- | --- | --- | --- |
| Leggere e decomprimere i blocchi | ovunque | Sì: li tiene in RAM (GB, non 16 blocchi) e scrive file sciolti | alto se oggi si legge dallo zip |
| Comporre il `.ter` 2048² | ovunque | Sì: numpy lo fa in 20-50 ms su un altro core, e in anticipo | medio |
| Mappa colore e PNG | ovunque | Sì: niente ciclo per pixel e CRC in Lua | medio-alto |
| `terrainFile` + `postApply`, ripack texture | motore | No | nessuno |
| Creare i TSStatic, primo caricamento shape | motore | Poco: lista già ordinata, `.cdae` già pronti | basso |
| Collisioni ProceduralMesh | Lua → motore | Poco: buffer già pronti, ma `createObject` e il caricamento restano | basso |
| `reloadCollision` | motore | No | nessuno |
| Alberi (Forest) | motore | No, solo pre-filtrare | basso |
| `map.reset` dell'IA | gioco | No (vedi alternative interne) | nessuno |

Negli spostamenti normali la composizione della finestra è già spezzata su molti frame (4 ms a frame): lì l'helper non toglie scatti, libera solo qualche ms a frame per gli FPS.

## Come parlerebbe con il gioco

- **File nella cartella utente** (consigliato per la prova): il mod scrive ogni mezzo secondo posizione e velocità dell'auto in `temp/ticino/req.json`; l'helper prevede la prossima finestra, scrive `win_<n>.ter` e la mappa colore con un nome temporaneo e li rinomina quando sono completi; il Lua controlla solo "il file c'è?" e fa lo scambio. Semplice, niente librerie, facile da debuggare.
- **Socket TCP su localhost**: BeamNG ha LuaSocket (lo usa BeamNGpy). Latenza più bassa, ma con file da 12 MB non cambia molto: il dato grosso passa comunque da un file.
- **BeamNGpy: no.** È pensato per BeamNG.tech, e ogni comando che manda viene eseguito dallo stesso Lua nel thread del gioco: aggiunge un passaggio, non toglie lavoro.
- **Memoria condivisa: non disponibile** dal Lua del gioco.

L'helper: prototipo in Python + numpy (`ticino_helper.py`, poi .exe con PyInstaller), che legge gli zip delle zone con accesso diretto (come già fa `zipremote.py`). Il mod quasi certamente non può avviarlo da solo (il Lua di BeamNG non lancia programmi; da verificare), quindi servirebbe un `avvia_ticino.bat` che avvia prima l'helper e poi il gioco.

## Rischi

- **Distribuzione:** un .exe non può stare in un mod del repository di BeamNG, e un exe non firmato fa scattare SmartScreen e antivirus. Per chi scarica il mod deve restare la strada in puro Lua: due percorsi da mantenere.
- **Sincronizzazione:** file letti a metà scrittura (si evita con nome temporaneo + rinomina), helper non avviato o crashato (il mod deve accorgersene da un file "battito" e tornare al Lua).
- **Previsione sbagliata:** se l'helper prepara la finestra sbagliata (teletrasporto, svolta), si torna al Lua per quella volta.
- **Guadagno incerto:** se il tempo del salto è soprattutto motore (oggetti, collisioni, foresta, IA), l'helper cambia poco. Per questo la misura viene prima.

## Alternative interne (senza processo esterno)

Queste servono a tutti, anche a chi scarica il mod, e probabilmente valgono più dell'helper:

1. **Salto su più frame con schermata di caricamento.** Il gioco resta in pausa ma ogni frame fa 30-50 ms di lavoro e mostra l'avanzamento: niente "non risponde", e si vede quanto manca. Rischio basso, effetto immediato sulla sensazione di blocco.
2. **Finestre di partenza già pronte.** La pipeline scrive nello zip base il `.ter` e la mappa colore della finestra di ogni punto di spawn (12 MB l'uno): il primo salto fa solo `postApply`.
3. **Solo il vicino al salto.** Foresta e oggetti solo degli anelli 0-1 al salto (non 3 s di alberi), il resto dopo con l'onda che c'è già.
4. **Mappa IA senza `map.reset` al salto:** rimandarla a dopo la schermata, oppure salvare il grafo IA in un file letto una volta sola.
5. **Blocchi senza compressione nello zip** (store): niente inflate durante il salto.
6. **Mappa colore senza ciclo per pixel:** già combinata nella pipeline, così il Lua copia righe intere come fa per l'altezza.

## Passi proposti

0. **Misura (una sera al PC, circa 30 minuti, con te presente).** Un salto a Lugano con il log dei tempi per ogni fase (finestra, applicazione, oggetti, collisioni, foresta, reload, mappa IA), aggiungendo le righe che mancano. Si capisce se è lento o bloccato e dove va il tempo. Qui si decide il resto.
1. **Correzioni interne (1-2 giorni di codice nel cloud):** salto su più frame con schermata e avanzamento, finestre di spawn pronte, salto limitato agli anelli vicini, mappa IA spostata. Atteso: niente blocco, qualche secondo di caricamento con la barra.
2. **Prova dell'helper (2-3 giorni):** `ticino_helper.py` che prepara finestra e mappa colore su richiesta via file; il Lua lo usa se c'è, altrimenti fa da sé. Stessa misura del passo 0. Lo teniamo solo se toglie almeno un terzo del tempo.
3. **Solo se conviene:** .exe con PyInstaller, `avvia_ticino.bat`, finestra successiva preparata in anticipo seguendo l'auto.

## Decisioni per te

- Va bene partire dalla misura e dalle correzioni interne, con l'helper come prova dopo?
- L'helper ti va bene anche se va avviato a parte e resta solo per il tuo PC (non nel mod pubblico)?
