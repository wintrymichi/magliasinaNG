# Piano: caricamento più veloce e prestazioni migliori

*Studio del 2026-10-26, copiato dal documento di progetto.*
## In breve

Il caricamento della v3.1.1 (152 s) è per più di metà la costruzione delle collisioni (physics 82,5 s), e metà di quei triangoli sono la pelle delle scarpate. Il secondo blocco sono gli oggetti (44,7 s): 20.718 oggetti, di cui 12.663 sono arredi di street\_life uno per uno. Si può accelerare senza cambiare nulla di ciò che si vede, perché le collisioni sono invisibili e gli arredi possono passare in una Forest con lo stesso aspetto.

Le cinque misure consigliate, in ordine:

1. **Kit di prova "cosa succede se"** (1 sera di test sul PC): zip di prova ricavati dalla v3.1.1 con un solo cambio ciascuno. Dicono quanto vale ogni misura prima di scriverla nella pipeline.
2. **Niente collisione sulla frangia della pelle** (2,3 M triangoli doppi sopra la roccia) e **collisione della pelle solo vicino a ciò che si guida** (strade, piazzali, sentieri); lontano basta il terreno che sta già pochi cm sotto. Stima: physics da 82 s a circa 40-55 s.
3. **Arredi, pali e lampioni in una Forest** invece di 15.400 TSStatic: stima objects da 45 s a circa 30 s e meno RAM.
4. **DAE compatti** (un indice per angolo, meno decimali): file circa -40 %, meno lettura XML e meno picco di RAM.
5. **FPS: prima misurare, poi toccare.** La vista più lenta è la scarpata della Cantonale (54-61 fps): la pelle (8 materiali per tile, 5 a ritaglio alfa) è la prima sospettata, ma va provato in gioco nascondendo un gruppo alla volta.

Tutte le stime sono calcoli dal contenuto dello zip, non misure: ogni misura va confermata in gioco con il protocollo più sotto.

## Punto di partenza

Misure in gioco della v3.1.1 (25.10, 0.40.3, RTX 4070, 2560x1440 Ultra): caricamento 152 s (objects 44,7 s, physics 82,5 s, fade 24,4 s), RAM picco 20,0 GB (13,4 GB a livello caricato), VRAM 6,5 GB, 61-89 fps. Lo zip pesa 1,58 GB, il livello estratto 8,36 GB, di cui 7,84 GB sono DAE di testo.

Cosa c'è nello zip rilasciato (letto oggi dal file `magliaso_pura_v3.1.1.zip`; triangoli = LOD più dettagliato):

| Gruppo | DAE (MB) | Triangoli (M) | Oggetti TSStatic | Collisione |
| --- | --- | --- | --- | --- |
| terrain\_skin (pelle scarpate) | 3.857 | 26,3 | 1.338 | sì, mesh visibile |
| roads (carreggiate, piazzali, usura, segnaletica) | 1.980 | 17,6 | 1.160 | sì sulle superfici (circa 11 M), no su usura e segni |
| buildings + details + extras | 983 | 4,5 | 861 | sì (dettagli tetto no) |
| vineyards | 419 | 2,5 | 766 | no |
| walls | 364 | 2,9 | 353 | sì |
| railway | 83 | 0,6 | 67 | sì |
| street\_life (arredi Italy: pallet, bidoni, panchine...) | piccoli | piccoli | 12.663 | sì |
| lampioni + pali | piccoli | piccoli | 2.719 | sì |

In tutto circa 56 M triangoli, di cui circa 46 M con collisione: la pelle da sola ne fa 26 M (57 %). La Forest ha 840.214 elementi in 43 tipi, più 25 GroundCover, 3.451 DecalRoad e 2.108 SpotLight. Le texture sono un problema minore: 535 PNG, 249 Mpx in tutto, una sola non potenza di 2.

Nel log del test v3.1 (stessa macchina) il tempo è diviso così: Terrain 2,7 s, GroundCover 0,8 s, Forest 3,9 s, TSStatic 31,2 s, DecalRoad 0,08 s, poi "Physics collision reloading" 137 s. Nella v2.7 la physics era 8 s: è cresciuta con la pelle e con i muri e le strade a mesh della v3.

## Dove va il tempo e la memoria

**Physics (82,5 s, il 54 %).** Dopo aver caricato gli oggetti il gioco costruisce la collisione statica da ogni triangolo degli oggetti con collisione "Visible Mesh Final": circa 46 M triangoli. La pelle ne porta 26 M, e tra questi 2,3 M sono la frangia di terra ritagliata che sta sopra la roccia, cioè triangoli doppi. Gran parte della pelle sta su scarpate lontane dalla strada dove nessuna auto arriva, e sotto c'è già il terreno (abbassato sotto la pelle, al massimo 7 cm misurati nel thread G1). Anche i tetti e le parti alte degli edifici hanno collisione, ma sono meno di 4 M triangoli.

**Objects (44,7 s).** Il gioco legge 7,84 GB di DAE di testo e crea 20.718 TSStatic. Il conto per oggetto conta più dei vertici: lo diceva già la misura della v2.4 (in `optimize_level.py`), e la fusione in tile di 384 m l'ha sfruttato per le mesh della pipeline. Gli arredi del gioco (Italy) invece sono copiati uno per uno: street\_life 12.663 oggetti, lampioni 2.108, pali 611. La pelle scrive ogni indice di angolo 4 volte (56 % del file), quindi metà del testo letto è ripetizione.

**RAM (20 GB di picco).** Il picco arriva durante il caricamento: testo XML dei DAE in memoria, la cache .cdae che il gioco scrive, e la struttura delle collisioni. Meno testo e meno triangoli di collisione abbassano il picco; quanto, si vede solo nel test.

**FPS (54-89).** Senza profilazione non si sa quale gruppo costa di più. Indizi: la vista più lenta è la scarpata della Cantonale (54-61 fps), dove la pelle ha 8 materiali per tile e 5 bande a ritaglio alfa (ogni banda è un draw call in più, anche nelle ombre). Il ponte di Ponte Tresa (61) e la rotonda di Magliaso (69-74) hanno più edifici, arredi e luci. Il bosco (77-83) è tra le viste più veloci, quindi alberi ed erba non sembrano il collo di bottiglia.

## Le misure, ordinate

Ordinate per guadagno atteso diviso rischio e sforzo. Nessuna cambia l'aspetto; quelle segnate "guida" possono cambiare come si comporta un'auto che esce di strada.

| # | Misura | Cosa migliora | Guadagno stimato | Rischio | Sforzo | Serve test in gioco |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Frangia della pelle senza collisione (le 5 bande in un oggetto a parte con collisione None, o un nodo Colmesh) | physics | circa -5 % dei triangoli di collisione, -4 s | basso: sotto c'è la roccia | 0,5 giorni | sì, solo il tempo |
| 2 | Collisione della pelle solo entro 15-20 m da strade, piazzali e sentieri; lontano resta il terreno (già sotto la pelle) | physics, RAM | se il 60 % della pelle è lontano: -15 M triangoli, physics circa -25 s (da calcolare prima nel cloud) | medio (guida): un'auto fuori strada su una scarpata lontana affonda di qualche cm nel rilievo della roccia | 1-2 giorni | sì, tempo + una prova di guida fuori strada |
| 3 | Arredi di street\_life, pali e lampioni come elementi Forest invece di TSStatic (le luci restano SpotLight) | objects, RAM, forse FPS | -15.400 oggetti su 20.718, objects circa -10/-15 s | basso-medio: la collisione dei modelli Italy in Forest va verificata | 1-2 giorni | sì |
| 4 | DAE compatti: un indice per angolo (misurato -42 % su 80 tile) e numeri senza zeri inutili | objects, RAM, zip | testo da 7,8 a circa 4,5 GB, objects forse -10 s | basso: cambia tutte le mesh, quindi CLAUDE.md chiede una prova di caricamento | 1 giorno | sì, caricamento + controllo visivo |
| 5 | Collisione semplice per gli edifici: muri fino a 4-5 m e un box del tetto, niente collisione su dettagli e parti alte | physics | circa -2/-3 M triangoli, -5 s | medio (guida): un salto su un tetto lo sente diverso | 2 giorni | sì |
| 6 | Texture già in DDS compresso (BC7/BC5 con mipmap) invece di PNG | primo caricamento, VRAM | conta soprattutto al primo avvio e sul portatile (conversione dei PNG) | basso se BC7 | 1 giorno + encoder nella pipeline | sì, primo avvio a cache vuota |
| 7 | Frangia della pelle in meno draw call (meno bande o bande unite nei tile lontani) | FPS sulle scarpate | da misurare (vista più lenta 54-61 fps) | medio: tocca l'aspetto delle scarpate appena rifatte | 1-2 giorni | sì, FPS + confronto visivo |
| 8 | Distanze di disegno e ombre per gruppo (pelle lontana, arredi, luci) secondo la profilazione | FPS | da misurare | medio: si nota se troppo corte | 1 giorno | sì |
| 9 | Cache .cdae già pronte nello zip | objects al primo avvio | da misurare | alto: il formato dipende dalla versione del gioco, la data dei file decide quale usa | da capire | sì, solo come esperimento |

Non consigliate ora: meno densità di erba e bosco o texture più piccole (sono compromessi visivi, e il bosco non risulta la vista lenta).

## Come misurare in gioco

Il kit "cosa succede se" si prepara nel cloud senza build: ogni zip è lo zip v3.1.1 con un solo cambio nei file `items.level.json` (come fa già nightly\_patch). Una sera sul PC basta per tutti.

| Zip di prova | Cambio | Dice quanto vale |
| --- | --- | --- |
| A | collisione None su tutta la pelle | tetto massimo delle misure 1 e 2 |
| B | collisione None su edifici, dettagli ed extra | tetto massimo della misura 5 |
| C | street\_life, lampioni e pali tolti | tetto massimo della misura 3 |
| D | pelle tolta del tutto | quanto costa la pelle in FPS e RAM |
| E | GroundCover tolti | quanto costa l'erba in FPS |

Regole per ogni prova, prese da CLAUDE.md: il PC principale, stesse impostazioni del test v3.1.1 (Ultra, 2560x1440, DX12), limite FPS in background spento solo per le misure FPS, cache del livello svuotata (`temp/levels/magliaso_pura`) per il caricamento "a freddo" e un secondo caricamento "a caldo", riga "Level loaded in" del log, memory.csv con il campionatore già usato, FPS nelle 6 viste di fps.csv per 8 s ciascuna. Alla fine rimettere lo zip v3.1.1, il db.json dei mod e togliere i file di prova.

Per gli FPS serve anche sapere dove va il tempo di una vista: le metriche del gioco (draw call, triangoli, tempo GPU) nelle 6 viste, con e senza ogni gruppo. Gli zip di prova D ed E lo danno in modo grezzo.

## Ordine dei lavori

1. **Nel cloud (mezza giornata):** calcolare quanta pelle sta oltre 15-20 m da strade, piazzali e sentieri, e preparare gli zip di prova A-E sulla pre-release nightly.
2. **Sul PC (una sera):** misurare v3.1.1 e A-E con il protocollo sopra. Da qui si decide cosa vale la pena.
3. **Prima tornata nella pipeline (rischio basso):** misure 1, 3, 4 e 6, tutte come step della build e non come patch (regola della PR #49). Poi una build nightly e un test di caricamento e FPS.
4. **Seconda tornata (tocca la guida):** misure 2 e 5, con una prova di guida fuori strada sulle scarpate e contro gli edifici prima della release.
5. **FPS:** misure 7 e 8 solo sul gruppo che la profilazione indica come il più caro, con screenshot prima/dopo dalla stessa posa.

Decisioni per te: se va bene che lontano dalle strade la scarpata usi la collisione del terreno (pochi cm sotto la pelle), e se vuoi la misura 9 (cache già pronte) come esperimento o la lasciamo stare.
