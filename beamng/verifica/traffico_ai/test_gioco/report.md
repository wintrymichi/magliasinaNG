# Test in gioco del traffico AI: nightly v3.2 (correzione ai_graph, issue #83)

- **Data:** 2026-12-18, 11:08-11:25 (ora locale), BeamNG.drive 0.41.0.0 build 332972, Windows, RTX 4070, limite 30 fps, audio a 0.
- **Mod attive:** solo `magliaso_pura_v3.2_nightly.zip` (asset del 2026-12-17 22:58Z, sha256 `0c810774…66bd`) e `magliaso_pura_v3.2_nightly_skin.zip` (sha256 `b425cce2…0dbf`). Cache delle shape svuotata prima dell'avvio.
- **Traffico:** `gameplay_traffic.setupTraffic(12)` (12 auto "simple traffic", nessuna auto parcheggiata). Auto del giocatore ferma sullo spawn di default (`spawn_magliaso`).
- **Metodo:** per ogni punto, camera libera alta e ferma, focus del traffico (`setFocus('custom')`) sul punto, le auto AI spostate su link guidabili entro 15-180 m, poi 240 s di registrazione: ogni 0,2 s tempo, id, x/y/z, imbardata, velocità, danno e link AI più vicino (`map.findClosestRoad`) di ogni auto (`traffic_<punto>.csv`, circa 14.600 righe per punto). Screenshot ogni 30 s, solo la vista del gioco senza UI.
- **Limiti del test:**
  - Le auto **non sono state riparate né resettate tra un punto e l'altro**: le auto distrutte in A restano ferme lì anche durante B, C e D (B è a 140 m da A).
  - Lo spostamento delle auto ha funzionato in A e B (9 auto su 12), ma in C e D solo per 2 auto. Il motivo: il gioco salva ogni link su un solo nodo, e il mio filtro scartava metà dei candidati. Le altre auto le ha portate lì il respawn del gioco: in D 10 auto su 12 stavano entro 250 m, in C circa la metà.
  - Il controllo del contromano fatto in gioco ha lo stesso difetto. Per questo l'ho ricalcolato a posteriori dai grafi salvati (`nav_<punto>.json`, raggio 250 m).

## Numeri per punto

| | A rotonda Magliaso | B cantonale / vicolo | C centro Agno | D tornanti Magliaso-Pura |
|---|---|---|---|---|
| auto in moto a 0/30/…/210 s | 12 10 4 6 3 0 0 0 | 10 5 5 1 1 0 0 0 | 10 7 10 9 9 7 10 7 | 10 7 2 0 0 0 0 0 |
| campioni in moto (>1 m/s) | 26 % | 17 % | 69 % | 12 % |
| urti (danno +100 in <1 s) | 13 | 5 | 14 | 12 |
| auto ferme >20 s | 12 | 12 | 5 | 13 |
| svolte brusche (>60° in <1 s a >5 m/s) | 0 | 0 | 0 | 0 |
| zig-zag | 0 | 0 | 0 | 0 |
| inversioni (ripassa in senso opposto) | 3 | 2 | 2 | 0 |
| retromarce >1,5 s | 13 | 12 | 0 | 0 |
| gira su se stessa (>270° in 15 s entro 15 m) | 1 | 1 | 1 | 0 |
| contromano su sensi unici (>1 s) | 19 * | 13 * | 0 | 0 (nessun senso unico) |
| uscite di strada (>10 m dal grafo per >1 s) | 0 | 0 | 0 | 0 |
| ingressi nel vicolo `tlm_1052x` | – | **1** | – | – |
| teletrasporti/respawn del gioco | 19 | 8 | 170 | 10 |

\* Sono tutti alla rotonda, sui rami di uscita `tlm_1072_j17→tlm_10722`, `tlm_49_j17→tlm_492` e `tlm_1061_j11→j12`. Ho ricontrollato le tracce: le auto percorrono l'anello nel senso giusto (antiorario), ma `findClosestRoad` restituisce il ramo di uscita vicino. Quindi sono **falsi positivi**, non auto contromano. Nelle stesse tracce però le auto **rallentano fino a fermarsi su `tlm_1072_j17` (775,-1134) e fanno retromarcia** (vedi sotto).

**In sintesi:** il blocco dell'issue #83 c'è ancora. In A, B e D dopo 90-150 s nessuna auto si muove più. La causa adesso è chiara: **non sono code dietro l'auto del giocatore**, ma **urti**, contro altre auto o contro i guardrail, che lasciano le auto distrutte sulla carreggiata. Solo C (Agno), dove il gioco fa molti respawn, resta in movimento.

## Eventi principali con coordinate

### 1. Ponte a nord della rotonda di Magliaso: grafo AI 6 m sotto la strada (causa del blocco in A e B)
Ho confrontato la quota delle auto con quella dei link su cui stavano (`dz_grafo.json`). Un solo tratto ha uno scarto grande, ed è proprio dove si forma il mucchio:

| link | scarto mediano z (auto − grafo) | z dei nodi | campioni |
|---|---|---|---|
| `tlm_2382 → tlm_391` | +6,0 m | 294,7 / 293,6 | 929 |
| `tlm_391 → tlm_392` | +6,3 m | 293,6 / 293,8 | 211 |
| `tlm_392 → tlm_393` | +5,9 m | 293,8 / 299,5 | 13.589 |
| `tlm_1093 → tlm_2382` | +3,5 m | 300,4 / 294,7 | 21 |

Le auto passano sul ponte a z ≈ 300, mentre i nodi `tlm_2382`, `tlm_391` e `tlm_392` stanno a circa 294, cioè nel letto del torrente sotto il ponte (ponte intorno a (790,-1090)). Il raggio dei nodi è 4 m, minore dello scarto di 6 m, quindi l'AI non "raggiunge" mai il nodo. Nella traccia l'auto 35247 gira in tondo a 1-2 m/s tra (788,-1100) e (792,-1093) (imbardata 154° → 5° → −62°), poi urta. In quel punto ci sono **12 urti tra auto** (9 in A e 3 in B, fino a 12.000 di danno) e **18 retromarce**. Le auto restano ferme lì per tutto il resto del test, 120-244 s. È il mucchio visibile negli screenshot A_062 e A_212.
**Da correggere:** la quota dei nodi `tlm_2382`, `tlm_391` e `tlm_392` nell'ai_graph, che deve stare sull'impalcato del ponte e non sul terreno.

### 2. Vicolo vicino a (684,-1021): un'auto ci entra
- B, auto 35322, da t=0,2 s a t=26 s, a circa 8 m/s. Parte da (684,-1021) sul link `tlm_10528→tlm_10529`, dove il vicolo corre a 3-4 m dalla cantonale, prosegue dritta a nord nel vicolo (`tlm_10529 … tlm_105225`, fino a (556,-881)) e poi il gioco la rimette altrove. Il vicolo è `type=private` con drivability 0,5, eppure l'AI lo percorre per 25 s. Probabilmente l'auto è stata agganciata al vicolo invece che alla cantonale, perché nel tratto 680-686 / -1037…-1010 i due assi quasi coincidono. Da (680,-1016) la cantonale piega a ovest e sale, mentre il vicolo continua dritto.
- A e B: tre urti "contro niente" (nessuna auto entro 8 m) con l'auto poi ferma tutto il test, proprio sul bivio cantonale/vicolo, a (683,-1013) e (682,-1012) su `tlm_10529→tlm_105210`. Accanto c'è vegetazione di bordo strada (edge_tall/edge_tuft, a 2 m).

### 3. Rotonda di Magliaso: le auto si fermano e fanno retromarcia sul lato sud dell'anello
Auto 35026 (t=19-24 s) e 35240 (t=36-40 s): percorrono l'anello `tlm_2842 → tlm_2843 → tlm_49_j17 → tlm_2832` a 7 m/s, rallentano sotto 1 m/s intorno a (765,-1138), si fermano su `tlm_1072_j17` (775,-1134) e poi fanno retromarcia verso sud-ovest. Le retromarce a (764,-1140) e (773-775,-1135) sono 6 e vengono da 5 auto diverse. Il nodo `tlm_1072_j17` sta dove si incontrano l'anello, l'ingresso da sud-est (`tlm_1072_j16→j17`) e l'uscita (`tlm_1072_j17→tlm_10722`), con un innesto molto stretto.

### 4. Tornanti Magliaso-Pura (D): urti contro i guardrail, poi traffico fermo
Su `strada_cantonale_11 … 125` ci sono 12 urti in 33 s, quasi tutti senza altre auto vicine, spesso con un guardrail (`italy_guardrails_basic`) o la sua testata a 1,5-3 m:
- (-203.6,-228.2) `strada_cantonale_11→12`: auto 34585 e 35247, guardrail a 1,6 m;
- (-146.8,-176.6) `strada_cantonale_111→112`: auto 34585, danno da 963 a 6.599, testata `italy_guardrails_basic_end_ccw` a 2,3 m;
- (-149.1,-158.1) `113→114`, a 9 m/s, con una quercia a 3,8 m; (-153.6,-178.3) e (-156.9,-182.4) `19…111`: auto 34849, danno fino a 6.068;
- (-174.7,-124.4) `119→120`: auto 34924, danno da 114 a 4.172, guardrail a 5,8 m; (-177.4,-123.5) auto 35026;
- (-259.8,-9.9) `strada_cantonale_135→136`: auto 34829, danno 13.808, testata del guardrail a 3,2 m.
Da t=92 s nessuna auto si muove più: 10 auto ferme tra (-206,-223) e (-145,-167). Probabilmente in curva le auto tagliano o allargano e prendono il guardrail. Da controllare la distanza dei guardrail dall'asse (raggio dei nodi 3,3-4,5 m) e la velocità nei tornanti (limite 16,7-22,2 m/s nel grafo).

### 5. Agno (C): un ostacolo sulla strada a (2290.5, 632.6)
Sul link `tlm_15762→tlm_15763` (raggio 2,3 m, drivability 0,5) ci sono **7 urti di 5 auto diverse nello stesso punto**. Le auto vanno verso ovest a circa 8 m/s e si fermano di colpo con 600-7.200 di danno, sull'asse della strada (0,3 m) e senza altre auto vicine. Il gioco le respawna e la scena si ripete. Nelle liste di oggetti e di forest della mappa non trovo niente entro 6 m: probabilmente è un muro o un edificio (mesh grande con il centro più lontano) che attraversa la strada. Lo stesso link ha anche gli eventi "gira su se stessa" e "inversione" di C.
Altri urti in C, isolati: (2338,579) `tlm_206/46`, due urti della stessa auto; (2384,558), idrante a 2,2 m, danno 6.150; (2379,661), tre urti leggeri; (2404,1319), danno 27.420.

## Log del gioco
`beamng_estratto.log`: nessun errore o warning su navgraph, `map.lua` o traffic. L'unico errore è `OnlineServiceProvider: Steam` (normale con l'avvio diretto). Il navgraph si carica regolarmente (`Navgraph loaded successfully, traffic signals are now active`), il traffico parte con "12 active / 12 total vehicles" e i 4 ingressi `world ready → DONE` sono senza eccezioni Lua.

## File
- `traffic_<punto>.csv`: i dati grezzi. Colonne: point, t, id, x, y, z, yaw_deg, speed, damage, n1, n2, road_dist, oneway, wrongway, drivability, rtype, state. Le colonne oneway/wrongway/drivability dentro il CSV sono inaffidabili: vedi i limiti del test sopra.
- `eventi.csv`: tutti gli eventi, con punto, tipo, auto, t, x, y, velocità, link e nota. `eventi_summary.json` contiene i conteggi.
- `dz_grafo.json`: i link con scarto di quota tra auto e grafo.
- `nav_<punto>.json`: il grafo AI del gioco entro 250 m da ogni punto. `points.json`: le coordinate dei punti; C è il nodo `tlm_2041`, vicino a `spawn_agno` (2472.6, 728.1).
- `screenshot/`: 8 screenshot per punto, ogni 30 s (1600 px). I più significativi: `A_rotonda_magliaso_092` e `_212` (mucchio sul ponte), `B_cantonale_vicolo_122`, `C_agno_centro_092`, `D_tornanti_062` e `_212`.
- `strumenti/`: l'estensione di test (`trafficotest.lua`) e gli script di analisi (`analizza.py`, `dz.py`, `ostacoli.py`).
