# Piano: mappa attuale a chunk

*Studio del 2026-10-26, copiato dal documento di progetto.*
## In breve

Si può fare: la mappa di oggi resta una sola, con un solo terreno. Gli oggetti pesanti (skin dei tagli, edifici, muri, strade, arredo) vengono divisi in **64 chunk da 1,54 x 1,54 km (2,4 km²)** e se ne tengono caricati solo i 3 x 3 attorno all'auto, cioè circa 21 km² sui 58,6 km² della mappa.

- **Guadagno atteso (stima):** il caricamento passa da 152 s a circa 50-70 s, con il picco di RAM da 20 GB a circa 9-11 GB. Oggi 127 s su 152 vanno in collisioni e oggetti, che sono proprio la parte che si dividerebbe.
- **Costo:** serve un mod Lua che carichi e scarichi i chunk mentre si guida, più un passo finale nella pipeline. Il resto della pipeline non cambia.
- **Incognita principale:** quanto scatta il gioco quando aggiunge un chunk a partita in corso (collisioni da ricostruire, DAE da convertire). Si misura in 1-2 giorni sul PC prima di scrivere il resto.

Raccomandazione: fare prima il test della fase 0 sulla v3.1.1 così com'è, e decidere dopo, con i numeri in mano.

## Com'è oggi

Oggi il livello carica tutto all'avvio. I numeri sotto sono quelli letti dallo zip della v3.1.1 nel thread sulle prestazioni.

| Parte | Quanto pesa | Si può dividere? |
| --- | --- | --- |
| Terreno 8192 x 8192 a 1,5 m (12,3 km di lato) | circa 200 MB, pochi secondi | No, resta intero (un solo TerrainBlock) |
| Collisioni (fisica) | 82,5 s del caricamento; 46 M triangoli, di cui il 57 % è la skin dei tagli | Sì, chunk per chunk |
| Oggetti (TSStatic) | 44,7 s; 20.718 oggetti, già uniti in quadrati da 384 m (`*_m3_*`) | Sì, i quadrati da 384 m entrano 4 x 4 in un chunk |
| Foresta | 840.000 alberi in un solo Forest | Dopo: prima la lasciamo intera |
| Strade AI, acqua, luci, siti | leggeri | No, restano intere (servono al traffico e alla mappa) |

Il lato di 1.536 m non è casuale: è 4 volte il quadrato da 384 m che `optimize_level` produce già, e 12.288 m di terreno fanno esattamente 8 x 8 chunk. Con 1,92 km (3,7 km², più vicino ai tuoi 3 km²) i bordi non tornerebbero con i quadrati di oggi.

## La proposta

Un solo livello `magliaso_pura`. Sempre caricati restano il terreno con GroundCover e materiali, le strade AI, l'acqua, la foresta e una "sagoma lontana" leggera di tutta la mappa. Il resto vive in cartelle `chunks/<ix>_<iy>/` e lo carica un mod Lua attorno all'auto.

1. **Griglia.** 8 x 8 chunk da 1.536 m, allineati ai quadrati da 384 m. Circa 30 contengono qualcosa, gli altri sono solo terreno.
2. **Finestra.** Restano caricati il chunk dell'auto e gli 8 attorno (4,6 x 4,6 km). Un chunk si carica quando l'auto arriva a 400 m dal suo bordo, e si scarica solo quando è a più di un chunk e mezzo di distanza, così non si caricano e scaricano di continuo andando avanti e indietro sul confine. A 100 km/h un chunk si attraversa in 55 s: c'è tempo.
3. **Caricamento a pezzi.** Il mod aggiunge gli oggetti di un chunk qualche alla volta, frame dopo frame, e ricostruisce le collisioni una volta sola alla fine, mentre l'auto è ancora lontana.
4. **Sagoma lontana.** Senza di essa, oltre i 2-3 km si vedrebbe terreno nudo. Basta una versione povera di tutta la mappa: edifici come scatole con il colore del tetto, niente collisioni. I far trees di oggi restano come sono.
5. **Spawn, teletrasporto, menu mappa.** Prima di mettere l'auto, il mod carica la finestra di arrivo dietro uno schermo di caricamento breve (pochi secondi).
6. **Camere libere e replay.** I chunk seguono la camera, non solo l'auto, così i video con drone e cinematiche continuano a funzionare.
7. **Traffico e auto parcheggiate.** Spawn solo nei chunk caricati. Le strade AI sono intere, quindi la navigazione non cambia.
8. **Pipeline.** Un nuovo passo finale `chunks`, dopo `optimize`, sposta gli oggetti nei file dei chunk e scrive l'indice per il mod. Tutti gli altri passi restano uguali, quindi le patch notturne si possono ancora fare prima di dividere.

## Rischi e incognite

| Incognita | Perché conta | Come si prova | Se va male |
| --- | --- | --- | --- |
| Ricostruire le collisioni a partita in corso | BeamNG ricostruisce la collisione statica di tutto il livello, non solo del chunk nuovo: può essere uno scatto di secondi | Fase 0: aggiungere un chunk alla v3.1.1 e cronometrare | Chunk più piccoli (768 m), oppure collisione della skin solo vicino alle strade (già nel piano prestazioni) |
| Conversione dei DAE | 0.40 svuota la cache `temp/levels` a ogni avvio, quindi ogni chunk viene convertito la prima volta che si carica | Fase 0: misurare la conversione di un chunk | Caricare in anticipo (ring a 2 chunk), oppure mettere i `.cdae` già pronti nello zip (esperimento già previsto nel piano prestazioni) |
| Pause della memoria Lua | EarthNG ha misurato pause di 300-420 ms | Fase 0 | Spezzare il lavoro su più frame |
| Oggetti che spuntano alla vista | Con un raggio di 1,5-3 km non si dovrebbero vedere, ma dall'alto (Lema, Monte Caslano) sì | Test in gioco con la sagoma lontana | Finestra 5 x 5 sui punti panoramici |
| Foresta | 840k alberi restano tutti in memoria | Misurare quanto pesano da soli | Più avanti, un Forest per chunk |

EarthNG (MIT), già guardato nel piano del Ticino, crea e cancella mesh e collisioni da Lua in 0.40: è la prova che la strada è percorribile, e il suo codice si può riusare.

## Fasi

In tutto circa 2-3 settimane di thread, tutte stime. Si passa da una fase all'altra solo se quella prima ha dato numeri buoni.

| Fase | Cosa | Dove | Sforzo | Si passa oltre se |
| --- | --- | --- | --- | --- |
| 0. Test | Un mod di prova sulla v3.1.1: toglie i TSStatic di un'area di 1,5 km e li rimette guidando. Si misurano scatto, RAM e collisione dell'auto sul chunk appena aggiunto | PC principale, 30 fps | 1-2 giorni | scatto sotto 1 s, collisioni giuste |
| 1. Pipeline | Passo `chunks`, indice dei chunk, sagoma lontana | cloud + build | 3-4 giorni | build nightly ok, `check_level` uguale |
| 2. Mod | Finestra 3 x 3, isteresi, caricamento a pezzi, spawn e teletrasporto, camera libera | cloud + PC | 4-5 giorni | giro Magliaso-Pura-Agno senza scatti |
| 3. Traffico, siti, gare | Spawn solo nei chunk caricati, cronometro delle gare | cloud + PC | 2-3 giorni | test con 12 auto AI |
| 4. Test completo | Caricamento, RAM, VRAM, FPS, screenshot | PC | 1 giorno | migliore della v3.1.1 |

Se la fase 0 va male, il ripiego senza streaming è dividere la mappa in 4 livelli separati (circa 6 x 6 km l'uno), ognuno caricabile da solo. Ognuno caricherebbe circa 1/4 della mappa, ma ai confini non si passa guidando.

Con il piano "Tutto il Ticino a chunk" questo progetto è in pratica il pilota: il mod e il passo `chunks` servirebbero anche lì.

## Decisioni per te

- [ ] Lato dei chunk: 1,54 km (2,4 km², consigliato perché torna con i quadrati di oggi) oppure circa 3 km² come dicevi?
- [ ] Avvio la fase 0 sul PC principale? Serve il PC acceso e il gioco chiuso all'inizio.
- [ ] Una volta finita, la versione a chunk sostituisce quella normale, oppure esce come zip a parte per un po'?
- [ ] Le ottimizzazioni del piano prestazioni (collisioni della skin, street\_life nel Forest) vanno prima, insieme, o dopo?
