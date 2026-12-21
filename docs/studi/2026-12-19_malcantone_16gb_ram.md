# Malcantone su 16 GB di RAM: piano

*Studio del 2026-12-19, copiato dal documento di progetto.*
## In breve

È fattibile, non è fantasia, ma in due livelli diversi:

- **Livello 1 (sicuro, nessuna perdita visibile):** togliere memoria che oggi non serve a niente. Stima: dal picco di \~28 GB privati (v3.2) a circa 15-18 GB. Il gioco parte su un PC da 16 GB con il file di paging, ma con scatti. Da solo non basta.
- **Livello 2 (il vero salto):** caricare gli oggetti a blocchi intorno all’auto, come già fatto per il Ticino. Stima: 9-12 GB, cioè gira bene su 16 GB. È il lavoro più grande e ha un rischio reale di micro-scatti quando si cambia blocco.

Tutti i numeri in GB sono stime dai file, non misure: nessun test in gioco è stato fatto (il PC è occupato).

## Perché BeamTAL ci riesce

Letto dalla cartella beamtal-v014 sul PC:

|  | BeamTAL | Malcantone v3.2/v3.3 |
| --- | --- | --- |
| Terreno | 16384² a 0,9 m (≈ 220 km², 0,8 GB) | 8192² a 1,5 m (0,2 GB) |
| Geometria (shape) | 1,75 GB di DAE | 5,3 GB di .cdae (10,9 GB di DAE) |
| Oggetti TSStatic | 4.076, ma solo 932 modelli diversi | ≈ 6.000, quasi tutti unici |
| Oggetti senza collisione | 2.055 su 4.076 (metà) | quasi tutti con collisione |
| Triangoli di collisione | pochi (modelli fatti a mano) | ≈ 30 M (scarpate 12,5 M, strade 11,6 M) |
| Alberi/oggetti Forest | 337 mila | ≈ 1,5 M (ciuffi d’erba lungo le strade 0,9-1,5 M) |
| GroundCover | 16, 9-31 mila elementi ciascuno | prati ≈ 1 M elementi |
| Texture | 0,63 GB | ≈ 0,25 Gpx, poche |

Non c’è un trucco magico: BeamTAL ha un terreno più grande ma **molta meno geometria unica**. Le stesse case e gli stessi chalet sono ripetuti (il gioco li tiene in memoria una volta sola), metà degli oggetti non ha collisione, e la vegetazione è quasi tutta procedurale. Il Malcantone invece è generato dai dati reali: ogni muro, strada, tetto e scarpata è un pezzo unico, e quasi tutto ha la collisione. Quello che pesa in RAM è la geometria unica e la sua copia per la fisica, non il terreno né le texture.

## Livello 1: togliere peso senza perdere niente

Ogni punto è un passo della pipeline, provabile da solo, come nell’ottimizzazione v3.2.

1. **Collisione solo dove un’auto può arrivare.** Le scarpate (12,5 M triangoli di collisione) servono solo vicino a strade e piazzali: oltre \~15-20 m dal bordo nessuna auto le tocca, e il terreno sotto ha già la sua collisione. Lo stesso per i tetti e la parte alta dei muri. Si vede uguale, si guida uguale. Risparmio stimato: il guadagno più grande del livello 1.
2. **Collisione semplificata per gli edifici.** Una scatola o pochi piani per casa al posto della mesh visibile (oggi la collisione è la mesh stessa). Le auto non sentono la differenza tra una facciata con le finestre in rilievo e una piatta.
3. **Niente collisione sugli oggetti decorativi** (ciuffi, rilievi, dettagli dei tetti, cartelli piccoli): come BeamTAL fa per metà dei suoi oggetti.
4. **Ciuffi d’erba lungo le strade da Forest a GroundCover.** Oggi 0,9-1,5 M oggetti Forest, ognuno tenuto in memoria; un GroundCover li genera vicino alla camera e non occupa niente lontano. Va tarato perché il risultato sia uguale.
5. **Ripetere invece di copiare.** Lampioni, pali, guard rail, panchine, cartelli: dove oggi sono fusi in grandi mesh uniche per tile, tenerli come modello ripetuto (Forest o TSStatic dello stesso file).
6. **Mesh più compatte:** vertici saldati, un solo indice per angolo, niente doppioni delle frange delle scarpate. Riduce la geometria in RAM e su disco.

Stima del livello 1: picco 28 → 15-18 GB. Non basta da solo per un PC da 16 GB, perché Windows e il gioco stesso (veicoli, interfaccia) vogliono già 5-6 GB.

## Livello 2: caricare a blocchi intorno all’auto

Come il Ticino: il terreno resta intero (è leggero), gli oggetti pesanti (scarpate, edifici, muri, strade, oggetti di strada) sono divisi in blocchi di \~1,5 km e ne restano caricati solo 3×3 intorno all’auto o alla camera libera. Lontano resta una versione leggera (case come blocchi, alberi lontani) così il panorama non sparisce.

- Il codice esiste già in gran parte nel Ticino (streaming degli oggetti, oggetti statici non dinamici, collisione solo vicino all’auto, case lontane in LOD).
- Stima: picco 9-12 GB e caricamento più rapido.
- Rischio: un piccolo scatto quando entra un blocco nuovo; nel Ticino è stato ridotto ma non eliminato del tutto. Il traffico IA e i radar devono restare validi anche dove il blocco non è caricato (la rete IA è separata, quindi va bene).
- Questa è la parte “senza perdere qualità” più delicata: vicino all’auto tutto resta identico, lontano si vede la versione leggera.

## Ordine proposto

1. **Misura (quando un PC è libero):** quanta RAM va a fisica, shape, Forest e GroundCover. Bastano 4 zip di prova “senza X” su un PC qualsiasi, anche il Linux. Senza questa misura i numeri sopra restano stime.
2. **Livello 1, punti 1-4** (i più sicuri), uno per commit, prova in gioco con le stesse 9 posizioni della v3.2.
3. Se il picco è ancora sopra \~12 GB: **livello 2** su un ramo a parte, prima come prova sul Malcantone v3.3.

## Giudizio onesto

- Arrivare a far **partire** il gioco su 16 GB: molto probabile già con il livello 1.
- Farlo **girare bene** su 16 GB senza perdita vicino all’auto: fattibile solo con il livello 2, che è un lavoro di più giorni e con il rischio degli scatti al cambio blocco.
- Arrivare ai numeri di BeamTAL senza togliere niente: no. Una mappa fatta a mano con modelli ripetuti sarà sempre più leggera di una mappa con ogni muro e tetto reale unico.
