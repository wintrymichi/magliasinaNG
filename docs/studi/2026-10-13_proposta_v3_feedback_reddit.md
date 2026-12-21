# Proposta v3 dal feedback della community (r/BeamNG, post v2.8)

Scritta il 13 ottobre 2026 dal thread di Reddit incollato da michi, confrontata con il repo (main al commit 6ab37cb) e con i difetti noti della v2.8. È una lista da cui scegliere: niente è ancora implementato.

Difficoltà: **facile** = poche ore, niente rebuild o un rebuild senza rischi; **media** = uno o due step della pipeline da toccare + test in gioco; **difficile** = lavoro lungo, molte iterazioni di build e test.

## Cosa dice la community, raggruppato

| Tema | Chi lo dice | Cosa c'è nel repo oggi |
|---|---|---|
| **Grafica "blocky, smeary, lacking detail", "PS2"** rispetto alle mappe vanilla | Mr_Dizzles (lungo), xXx-c00L_BoY ("more detail?"), Rh0de5 ("graphics will need polishing") | È la critica principale e anche michi l'ha ammessa ("polishing is next"). Il terreno ha `BASE_TEX = 1024` (`terrain.py:58`) su 151 km²: da lontano il colore del suolo è una macchia sfocata. Edifici LoD2 di swissBUILDINGS3D con facciate generiche. |
| **Strade "old school, jagged" (stile RBR)** ma buone da guidare | Rh0de5 | Le superfici stradali sono costruite su celle da 0.5 m (`network_mesh.py`) e lisciate con un thin plate a 12 m (25 m sulla cantonale, `surface_fit.py:38`). I bordi seguono i poligoni del rilievo: da qui, probabilmente, l'effetto "seghettato" (dedotto, non misurato). |
| **Camber / pendenza trasversale** | BrunoEye ("How did you deal with road cambers?") | La pendenza trasversale è quella misurata dal LiDAR e conservata dal fit (`surface_fit.py`: "grades, cross slopes … pass unchanged"); non c'è una sopraelevazione progettata nelle curve. Domanda a cui si può semplicemente rispondere. |
| **Windows DX12 non carica la scena**, serve Vulkan | Rh0de5; NaiveCranberry (specs) | README e sito dicono di usare DX11 (`-gfx dx11`). Vulkan su Windows non è menzionato; il test v2.8 è stato fatto solo su Linux nativo. |
| **PC scarsi** ("nuclear reactor my PC", "my 1060") | The_c0mmentat0r | Un solo zip, impostato per 16 GB di RAM. Nessuna versione leggera. |
| **Non fidarsi del download / vorrebbero il repo ufficiale BeamNG** (anche per GeForce Now) | Mr_Dizzles, THORPE_CORPS, Webtruster, Strong-Salad | Release su GitHub sì, ma senza checksum né prova che lo zip sia quello costruito dal workflow. Upload al repo ufficiale rifiutato per dimensione; michi sta scrivendo allo staff. |
| **Anteprime in vista abitacolo, immagini pulite al posto del video "flashy"** | MatterOk1923 | Le note v2.8 hanno driver view, chase e aerea; nessun video di guida semplice e senza montaggio. |
| **Sito "obnoxious"** (ma a qualcuno piace) | Sea_Cat675 vs onthatmtntop | Esiste `?classic`, ma il default è la versione animata. |
| **Uso di AI non dichiarato** (percezione) | felixthedelix2, thatoneshadowclone, CybyAPI, Mr_Dizzles | Dichiarato solo nell'edit del post. Il moderatore CorvetteCole lo considera normale. |
| **Traffico "kinda works"** | Lagerlat | Difetto noto: l'AI si ferma a Mugena, Vezio, Miglieglia, Pura. |
| **Pipeline per altre regioni** (Lucerna, Slovenia/clss.si, chi lavora con dati GIS) | Ariansrt, Marsovtz, widen_contract, mre16, lolzimcoolwow | Pipeline aperta ma scritta per il Malcantone (origine LV95 fissa in `config.py`, sorgenti swisstopo). Nessuna guida "fai la tua regione". |

## Difetti noti della v2.8 ancora aperti

Bande chiare seghettate sui muri in pietra (tornante cantonale, strada di Arosio), lastre chiare sulle spalle del ponte della Magliasina, chiazze chiare nell'erba ad Agno, un cartello "tenere la destra" doppio, l'AI che si ferma sugli scalini della strada a Mugena, Vezio, Miglieglia e Pura.

## Proposta v3, in ordine di priorità

### 1. Fiducia e distribuzione (impatto alto, facile)
Prima della grafica, perché oggi è la cosa che impedisce a molti di provarla.
- **Checksum SHA-256** nelle note di release e **attestazione di build** di GitHub Actions (prova che lo zip viene da quel workflow e da quel commit). Facile.
- Link a una scansione **VirusTotal** dello zip. Facile.
- **Repo ufficiale BeamNG**: continuare il contatto con lo staff; se serve, preparare una versione leggera (punto 3) che stia nei limiti. Facile da preparare, dipende dallo staff.
- Dichiarare in modo chiaro, in alto nel README e sul sito, come è fatta: dati ufficiali + pipeline Python scritta con Claude Code + controlli a mano in gioco. Toglie l'argomento "non l'ha detto". Facile.

### 2. Windows: che carichi al primo colpo (impatto alto, facile–media)
- Testare la v2.8 su **Windows con DX12, DX11 e Vulkan** e scrivere in README/sito l'opzione che funziona (oggi diciamo DX11, un utente dice Vulkan). Facile, serve un PC Windows (il laptop il portatile è sotto i requisiti, quindi va bene solo per un test di "carica o no").
- Se DX12 resta il problema, capire cosa pesa (texture, numero di oggetti) e ridurlo. Media.

### 3. Versione "lite" per PC scarsi (impatto alto, media)
Uno zip in più dallo stesso workflow: alberi lontani più radi, distanze di disegno più corte, texture degli edifici a metà risoluzione, niente sottobosco. Utile per GTX 1060 / 8 GB di RAM e forse per stare nei limiti del repo ufficiale. Media.

### 4. Grafica vicino alla strada (impatto più alto sui giocatori, media–difficile)
Concentrarsi su ciò che si vede guidando, non su tutta la mappa.
- **Materiali del terreno**: usare materiali con texture di dettaglio e macro (come nel livello Italy del gioco) al posto del colore sfocato dell'ortofoto; più risoluzione vicino alle strade. Media. È la correzione con più effetto sul "smeary".
- **Bordi delle strade**: bordi lisciati lungo l'asse (curve continue invece dei contorni del rilievo), cordoli e banchine più puliti. Media–difficile. Risponde a "jagged/old school".
- **Edifici**: facciate più ricche e varie (intonaci ticinesi, persiane, davanzali), tetti in coppi/piode con texture vere, finestre con profondità. Difficile, ma è dove la critica "PS2" colpisce di più.
- **Alberi vicino alla strada**: modelli vanilla di qualità più alta entro ~100 m; il limite noto delle foglie nere sugli alberi lontani resta invisibile dalla strada.

### 5. Chiudere i difetti noti della v2.8 (impatto medio, facile–media)
- Cartello "tenere la destra" doppio: facile (`doubles.py`).
- Chiazze chiare nell'erba ad Agno e lastre chiare sul ponte della Magliasina: media (materiale/normali da trovare con il renderer, poi test in gioco).
- Bande seghettate sui muri in pietra: media (cime dei muri che seguono altezze rumorose).

### 6. Traffico e AI (impatto medio, media)
Togliere gli scalini sulla strada Arosio–Miglieglia e a Pura dove l'AI si ferma, poi rifare il giro AI su tutta la rete. Così "traffic kinda works" diventa "funziona". Media.

### 7. Presentazione (impatto medio, facile)
- Galleria di screenshot in **vista abitacolo** (cofano/interno) in vari villaggi, e un **video di guida semplice**, una ripresa sola, niente montaggio: per esempio la Penudria da Gravesano ad Arosio. Facile, serve il PC di michi.
- Sito: **classic come default**, la versione animata come opzione. Facile.
- Rispondere a BrunoEye sul camber: è quello reale del LiDAR, senza sopraelevazione artificiale.

### 8. Pipeline per altre regioni (impatto sulla community, difficile)
Molti la vogliono (Lucerna, Slovenia, chi fa GIS). Un primo passo realistico: una **guida "solo terreno"** (dal LiDAR al PNG 16 bit per BeamNG, la risposta data a Marsovtz scritta bene) e l'area definita da un file di configurazione invece che da costanti. Il resto (edifici, strade) dipende da dati che esistono così solo in Svizzera. Facile la guida, difficile la generalizzazione.

## Se dovessi scegliere tre cose per la v3
1. Fiducia + Windows (punti 1 e 2): poco lavoro, sblocca chi oggi non la scarica o non riesce a caricarla.
2. Materiali del terreno e bordi delle strade (punto 4, prime due voci): risponde direttamente a "smeary" e "jagged".
3. Difetti noti + AI (punti 5 e 6): chiude la lista della v2.8.
