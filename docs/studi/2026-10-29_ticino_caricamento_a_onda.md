# Piano: caricamento dei chunk a onda

*Studio del 2026-10-29, copiato dal documento di progetto.*
## In breve

La tua idea si può fare e in parte manca proprio: oggi lo streamer crea gli oggetti di un chunk nuovo **nell'ordine in cui legge i tile**, non dal più vicino al più lontano, e mentre prepara il terreno nuovo **ferma del tutto** la creazione degli oggetti vicini. Propongo tre fasi: (1) l'onda nel codice Lua, senza cambiare la grafica, provabile subito; (2) pezzi più piccoli e già convertiti dalla build; (3) prove sul PC per lo scatto del terreno.

Cosa resta del lag dopo le correzioni di ieri (HANDOFF del 28.10, prove sul tuo PC):

| Scatto | Quanto | Ogni quanto | L'onda aiuta? |
| --- | --- | --- | --- |
| Spostamento del terreno | \~0,2 s in un frame | ogni \~1,5 km dritti | poco: è una sola operazione del motore (fase 3) |
| Prima comparsa di shape grandi | 60-110 ms, primo disegno fino a 375 ms | in zone nuove | sì, se i pezzi sono più piccoli e in ordine di distanza (fasi 1-2) |
| Ricostruzione collisioni | \~25 ms | ogni 64 m | no, già piccola |
| Oggetti lontani prima dei vicini, vicini in attesa del terreno | ritardo visibile, picchi sommati | a ogni cambio di tile (384 m) | sì, è esattamente la tua idea (fase 1) |

## Come carica oggi

Ogni frame lo streamer fa **una sola** di queste cose, in questo ordine di precedenza: celle di collisione, ricostruzione collisioni, file del terreno nuovo, oggetti, alberi, tile lontani.

- **Raggi per gruppo** (già un "carica in parte" quello che è lontano): arredo stradale 2 tile, segnaletica e dettagli case 3, strade, muri e scarpate 5, edifici e acqua 6 (un tile = 384 m). Oltre, solo il terreno lontano semplificato.
- **Alberi**: tutti nel tile dell'auto e in quelli accanto, poi diradati (60 % a 2 tile, 35 % a 3, 20 % a 4). Già in ordine di distanza, ma prima vengono tutte le rimozioni.
- **Oggetti**: prima quelli che collidono, poi le cancellazioni, poi tutti gli altri **in ordine di lettura dei tile** (riga per riga), così un edificio a 2 km può nascere prima del muretto davanti all'auto.
- **Terreno nuovo**: finché il motore scrive i file della finestra nuova (4 ms a frame, per molti frame) gli oggetti vicini **aspettano**. La finestra però si sposta quando l'auto è ancora ad almeno 768 m dal bordo: c'è tempo, i vicini possono passare prima.
- **File dei tile**: i dati degli oggetti dell'anello successivo si leggono in anticipo quando lo streamer non ha altro da fare; quelli degli **alberi no**, si leggono nel frame in cui serve il primo albero del tile.

## Fase 1: l'onda nel codice Lua (subito, la grafica non cambia)

Solo `objects.lua`, `forest.lua` e `stream.lua` del mod Ticino. Alla fine è tutto uguale a oggi; cambia solo **l'ordine** in cui le cose arrivano.

1. **Oggetti ad anelli.** Dopo un cambio di tile la coda va in quest'ordine: collisioni (fisica) → anello 0 e 1 (il tile dell'auto e quelli accanto) → cancellazioni delle cose uscite di raggio → anelli 2, 3, 4… verso l'esterno. Quello che era rimasto in coda dal tile precedente viene rimesso in ordine rispetto al tile nuovo.
2. **Alberi a due passate.** Anelli 0-1 completi subito; poi gli anelli lontani al 40 % della loro quota, dall'interno verso l'esterno; poi le rimozioni; poi una seconda passata che completa gli anelli lontani. Il bosco lontano compare prima "rado" e si riempie a onda, come hai descritto.
3. **I vicini passano davanti al terreno.** Se ci sono ancora oggetti o alberi degli anelli 0-1 in coda, si fanno prima dei file della finestra nuova del terreno (c'è almeno 768 m di margine).
4. **Alberi letti in anticipo.** Nei frame liberi si leggono i file degli alberi dell'anello appena fuori raggio, come già si fa per gli oggetti, così la lettura non cade nel frame del cambio di tile.
5. **Un oggetto pesante per frame.** Se un oggetto ha appena impiegato più di 40 ms, quel frame non ne crea altri (oggi può sommarne due o tre e fare un picco doppio).
6. **Diagnostica.** Nel file `ticino_perf.csv` anche il tempo tra il cambio di tile e "anello 1 completo", per misurare sul PC se l'onda serve davvero.

I punti 1 e 2 li avevo già abbozzati prima del tuo messaggio: stanno solo nella mia copia, niente è stato inviato su GitHub. Tutti i valori (40 %, anelli vicini = 1, 40 ms) si possono cambiare senza ricompilare, dal file `ticino_stream_cfg.json` già previsto per le prove.

## Fase 2: pezzi più piccoli e già pronti (build, dopo la fase 1)

L'onda funziona solo se ogni pezzo costa poco: oggi un tile di edifici o di cartelli è una sola shape da 384 m e il motore la crea e la disegna la prima volta in un frame solo (fino a 110 ms per crearla, fino a 375 ms al primo disegno).

- **Shape già convertite.** Mettere negli zip le `.cdae` già convertite (o far girare il warm-up dopo l'installazione), così nessuna zona nuova converte modelli mentre guidi. È già nella lista del thread delle build (HANDOFF punto 3).
- **Tile pesanti divisi in 4.** I gruppi più pesanti (edifici, scarpate, cartelli, rotonde) in pezzi da 192 m invece di 384 m: ogni pezzo costa circa un quarto e l'onda li sparge su più frame. Stessa grafica, solo tagliata diversamente.
- **Versione "lontana" degli edifici (da decidere).** Per gli anelli 4-6 una shape semplificata degli edifici (meno triangoli, senza dettagli), sostituita da quella completa quando ti avvicini. Si nota solo da lontano, ma è un cambio di grafica: lo faccio solo se lo approvi.

Questa fase tocca la build delle zone (lo fa il thread che unisce il Ticino): la coordino con lui prima di cambiare qualcosa.

## Fase 3: lo scatto del terreno (prove sul PC)

Lo 0,2 s ogni \~1,5 km è il motore che carica la finestra di terreno nuova (2048 × 2048 punti, 3 km) in un frame: non si può dividere a onda dal Lua. Tre prove possibili, in ordine di rischio:

1. **Misurare dove va lo 0,2 s** (posizione, file, `postApply`, mappa colori) con la diagnostica che c'è già: senza questo numero il resto è a occhio.
2. **Finestra più piccola, terreno lontano più vicino.** 1024 × 1024 punti (1,5 km) invece di 3 km: il caricamento dovrebbe costare circa un quarto, ma l'erba e il terreno dettagliato finirebbero a \~700 m invece di \~1,1 km, oltre c'è il terreno lontano semplificato. Cambia un po' la grafica da lontano: solo se ti va bene dopo averlo visto.
3. **Due blocchi di terreno che si danno il cambio.** Il secondo, nascosto, carica la finestra nuova in anticipo e poi i due si scambiano. Non so se BeamNG regge due TerrainBlock (fisica, erba): è un esperimento, potrebbe non funzionare.

## Prove e decisioni

La fase 1 la scrivo e la controllo qui nel cloud (simulazione dello streamer fuori dal gioco, che c'è già nel repo), sul mio branch, senza toccare il PC. La prova vera è sul tuo PC, con lo stesso volo automatico di ieri (Lugano e autostrada), confrontando `ticino_frames.csv` prima e dopo: solo quando dici tu.

Cosa ti chiedo:

- [ ] Approvi la **fase 1**?
- [ ] Fase 2: divido i tile pesanti in 4 (grafica uguale)?
- [ ] Fase 2: edifici semplificati da lontano (grafica diversa da lontano)? Consiglio di aspettare la misura della fase 1.
- [ ] Fase 3: quando posso usare il PC per misurare lo scatto del terreno?
