# Test in gioco del traffico AI, giro 2: nightly v3.2 del 18/12 13:08Z (issue #83)

- **Data:** 2026-12-18, 14:15-14:32 (ora locale). BeamNG.drive 0.41.0.0 build 332972, RTX 4070, limite 30 fps, audio a 0.
- **Mod attive:** solo `magliaso_pura_v3.2_nightly.zip` (asset del 2026-12-18 13:08:56Z, run 50301248357, sha256 `8b4ba6e5…9740`) e lo zip `_skin`, invariato (`b425cce2…0dbf`). Cache `temp/levels/magliaso_pura` svuotata.
- **Metodo:** come nel giro 1 (`../test_gioco/report.md`), con quattro correzioni:
  - **le 12 auto vengono riparate** (`obj:requestReset(RESET_PHYSICS)`) **e ridistribuite su tutti i link guidabili entro 15-180 m** a ogni punto. Le auto spostate sono 12, 12, 12 e 11 su 12, contro le 2 del giro 1 in C e D;
  - la registrazione parte 4 s dopo lo spostamento;
  - ogni teletrasporto (mio o del gioco) è in `teleports.json`, con punto, secondo, auto e posizione;
  - i sensi unici sono letti nei due versi del link.
- **Punti:** A rotonda di Magliaso (772,-1125); B cantonale/vicolo (684,-1021); C Agno (2290,632), il punto dei 7 urti del giro 1; D tornanti (-185,-165), con la camera sui nodi `strada_cantonale_11…142`.

## 1. Il ponte a nord della rotonda è ancora sotto la strada, e ho trovato il perché

`check_grafo.json` riporta i nodi del grafo AI del gioco:

| nodo | z giro 1 | z giro 2 (nightly 13:08Z) | impalcato (raggio verticale) |
|---|---|---|---|
| `tlm_2382` | 294,7 | 296,6 | |
| `tlm_391` | 293,6 | **293,6** | 300,4 |
| `tlm_393` (prima `tlm_392`) | 293,8 | **293,8** | |

Nello zip le AI road `tlm_39` e `tlm_238` hanno i nodi a z 300,5-300,6 e `useSubdivisions: false` (tutte le 3.462 AI road hanno `useSubdivisions` false, come richiesto). Il gioco però li **riporta sul terreno al caricamento**. Con `useSubdivisions` false, `map.lua` legge `road:getNodePosition(i)`, e il motore proietta i nodi di una DecalRoad sul terreno, cioè nel letto del torrente sotto il ponte.

Ho fatto due prove brevi di caricamento (`ponteprova.json`, `ponteprova2.json`):
- **`overObjects` impostato a runtime** (`setField` + `postApply`): non cambia niente, i nodi restano a 293,6-296,6.
- **`overObjects: true` nel file del livello** (override in `mods/unpacked` delle sole road `tlm_39`, `tlm_238`, `tlm_1093` e `tlm_42`): i nodi restano a **300,5-300,6** e il navgraph ricostruito mette `tlm_2382` a **300,6**. **Questa è la correzione**: nella pipeline, ai_graph deve dare `"overObjects": true` alle AI road che passano su ponti o mesh. In alternativa, a tutte quelle con un oggetto sotto, ma vanno poi controllate le strade sotto i ponti, che non devono salire sull'impalcato. L'override l'ho tolto dopo la prova.

Effetto nel test: gli scarti di quota tra auto e grafo (`dz_grafo.json`) sono gli stessi del giro 1 (+6,0/+6,3 m su `tlm_391→393→394`). Al ponte ci sono di nuovo **5 urti tra auto in A, più 2 in B** (auto 35054 e 35172, laterale, a 7,2 m/s). Ci sono anche **20 episodi di "gira su se stessa"**: in B l'auto 35261 gira in tondo per 3 minuti intorno a (772-782, -1088…-1098), a 11 m dal grafo. Infine **5 auto restano ferme sul ponte o subito dopo** per 75-205 s.

## 2. Numeri per punto, giro 1 → giro 2

| | A rotonda | B cantonale/vicolo | C Agno | D tornanti |
|---|---|---|---|---|
| auto in moto a 0/30/…/210 s, giro 1 | 12 10 4 6 3 0 0 0 | 10 5 5 1 1 0 0 0 | 10 7 10 9 9 7 10 7 ¹ | 10 7 2 0 0 0 0 0 ² |
| auto in moto a 0/30/…/210 s, giro 2 | 11 11 10 11 4 3 1 0 | 12 8 4 4 3 1 1 2 | 12 8 6 4 1 2 1 1 | 12 1 1 1 1 0 0 0 |
| campioni in moto (>1 m/s) | 26 → **44 %** | 17 → **27 %** | 69 → **33 %** | 12 → **10 %** |
| urti (danno +100 in <1 s) | 13 → **8** | 5 → **8** | 14 → **1** | 12 → **9** |
| auto ferme >20 s (episodi) | 12 → 16 | 12 → 11 | 5 → 12 | 13 → 13 |
| auto in moto dopo 4 min | 0 → **0** | 0 → **2** | 7 → **1** | 0 → **0** |
| teletrasporti del gioco | 19 → 15 | 8 → 12 | 170 → 38 | 10 → 13 |
| svolte brusche / zig-zag / inversioni | 0 / 0 / 3 → 0 / 0 / 3 | 0 / 0 / 2 → 0 / 0 / 3 | 0 / 0 / 2 → 0 / 0 / 1 | 0 / 0 / 0 → 0 / 0 / 0 |

¹ Giro 1, C: centrato sul centro di Agno (2476,730); il gioco faceva 170 respawn, quindi le auto "ripartivano" sempre. ² Giro 1, D: 10 auto non riparate, che venivano dagli altri punti.

**In sintesi:** il traffico si ferma ancora in tutti e 4 i punti, al più tardi dopo 2-3 minuti. In A le auto ora girano più a lungo (10-11 su 12 fino a 90 s, contro 4-6), ma il ponte le blocca comunque. In C con 12 auto vicine si vede un blocco nuovo (§4). In D la colonna si blocca già dopo 30 s.

## 3. Vicolo `tlm_1052` (684,-1021)
- **Nessuna auto percorre il vicolo**: zero eventi "nel vicolo" (nel giro 1 un'auto ci era stata 25 s).
- L'auto 34587, che avevo piazzato io 4 s prima a (682,-1018) sul link `tlm_105211→105214`, cioè sul lato destro della cantonale dove passa anche il vicolo, a t=0,2 s va a nord a 6,6 m/s. Al bivio rallenta, gira verso la cantonale che sale (rotta da 104° a 150°) e **urta a 2 m/s** a (682.6,-1013.4), con danno 1.592 e poi 3.302. Resta ferma lì per tutti i 240 s. È lo stesso punto dei 3 urti del giro 1 (683,-1013). L'oggetto più vicino in forest/items è la vegetazione di bordo (`edge_tall_a`/`edge_tuft_a`, a 3,3 m). Probabilmente c'è un muro o una scarpata tra il vicolo e la cantonale che sale, e l'auto agganciata al vicolo ci finisce contro.

## 4. Agno (C)
- **Ostacolo a (2290.5, 632.6):** di nuovo un urto nello stesso punto (auto 34832, a 8,1 m/s, danno 761, poi ferma per 221 s, `tlm_15763→15766`). Dietro di lei c'è l'auto 35054, ferma senza danni a (2298,638). In forest/items non c'è niente entro 6 m: probabilmente è un edificio o un muro sulla traiettoria.
- **Blocco all'incrocio (2382.6, 663.1)** (`tlm_15181`): l'auto 35061, quasi senza danni (8), è ferma dal secondo 51. Dietro di lei c'è una **coda di 6 auto intatte** su `tlm_601 → 233 → 235 → 236 → 238 → 2311`, rivolte a nord-est e distanti 8 m l'una dall'altra, ferme da 55-160 s fino alla fine. Nel giro 1 nello stesso punto (2379,661) c'erano 3 urti leggeri. È da controllare la precedenza o il segnale a quell'incrocio, oppure un ostacolo davanti a 35061.
- Ci sono anche 2 auto ferme senza danni a (2490-2499, 575) su `tlm_42751x`.

## 5. Tornanti (D): un incidente all'inizio blocca tutta la colonna
Velocità al momento dell'urto, con l'oggetto più vicino:
- **(-174.3,-124.3)** `strada_cantonale_132→133`: auto 34832 a **8,2 m/s** al secondo 0,4, danno 10.885. Guardrail a 5,5 m e quercia a 5,7 m (anche nel giro 1 un urto qui, a (-174.7,-124.4)). **Dietro di lei 5 auto intatte in colonna** (35147, 35261, 35061, 35345, 35268) da (-178,-123) a (-207,-87), ferme dal secondo 16-22 fino alla fine.
- **(-149.0,-158.2)** `122→123`: auto 35054 a **10,1 m/s**, danno 2.983. Quercia a 3,9 m, come nel giro 1.
- **(-205.7,-223.2)** `13→14`: auto 34966 a **9,2 m/s**, danno 919. **Guardrail a 1,2 m**, come nel giro 1 a (-203.6,-228.2).
- **(-256…-258, -10…-12)** `159→161`: auto 35172 a **9,7 m/s** contro un oggetto (danno 3.297), poi 34839 a 6,0 m/s e 34931 a 4,2 m/s contro di lei. Nel giro 1 qui c'era 34829 con danno 13.808 e la testata del guardrail a 3,2 m.
- **(-299…-303, 9…13)** `169→171`: auto 34587 a 5,8 m/s e 34966 a 6,1 m/s; non trovo oggetti entro 6 m.

Le velocità d'urto (6-10 m/s, cioè 22-36 km/h) sono basse per un'auto che resta sulla sua corsia. Probabilmente nei tornanti l'AI allarga o taglia e prende il guardrail o la scarpata. Il grafo dà 16,7-22,2 m/s di limite in questo tratto.

## 6. Altro
- Contromano: 10 casi in A, 21 in B e 2 in C, tutti di 1-3 s sui rami a senso unico della rotonda e degli spartitraffico, gli stessi del giro 1. Lì, come nel giro 1, sono falsi positivi di `findClosestRoad` (sceglie il ramo vicino), da non leggere come auto contromano senza guardare la traccia.
- Retromarce: 21 in A e 34 in B, quasi tutte al ponte e intorno a (772-790, -1088…-1110).
- Log del gioco (`beamng_estratto.log`): l'unico errore è `OnlineServiceProvider: Steam` (normale). Nessun errore o warning su navgraph, map.lua o traffic. Traffico partito "12 active / 12 total" in 7 s.

## Da correggere, in ordine
1. **`overObjects: true` sulle AI road dei ponti** (provato: i nodi restano sull'impalcato). Senza questa correzione il ponte di Magliaso continua a bloccare A e B.
2. **Tornanti `strada_cantonale_11…171`**: guardrail e alberi a 1-6 m dagli urti; distanza dei guardrail dall'asse, raggio dei nodi e velocità.
3. **Agno**: l'ostacolo a (2290.5,632.6) e il blocco all'incrocio (2382.6,663.1).
4. **Bivio vicolo/cantonale (683,-1013)**: l'auto agganciata al vicolo ci urta. Andrebbero separati i due assi nel tratto 680-686 / -1037…-1010, oppure il vicolo dovrebbe partire più a nord.

## File
- `traffic_<punto>.csv`: campioni ogni 0,2 s (colonne come nel giro 1; qui oneway e wrongway sono già letti nei due versi). `eventi.csv` ed `eventi_summary.json`: eventi e conteggi; nelle note degli urti c'è la velocità d'urto e l'auto o l'oggetto più vicino.
- `teleports.json`: ogni reset/teletrasporto con punto, secondo, auto e posizione (`mine` = mio).
- `check_grafo.json`, `ponteprova.json`, `ponteprova2.json`: prove sul ponte. `dz_grafo.json`: scarti di quota.
- `nav_<punto>.json`, `nav_ponte.json`, `points.json`, `beamng_estratto.log`.
- `screenshot/`: A_010 e A_130 (ponte), B_040 e B_160, C_040 e C_190 (Agno), D_010 e D_070 (tornanti).
- `strumenti/`: `trafficotest2.lua`, `ponteprova.lua`, `override_overObjects.md`.
