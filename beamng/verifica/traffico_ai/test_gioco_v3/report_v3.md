# Test in gioco del traffico AI, giro 3: nightly v3.2 con overObjects sui ponti (issue #83)

- **Data:** 2026-12-18, 14:55-15:12 (ora locale). BeamNG.drive 0.41.0.0, limite 30 fps, audio a 0.
- **Mod attive:** solo `magliaso_pura_v3.2_nightly.zip` (asset del 2026-12-18 13:46:44Z, run 50307789388, 1.447.926.408 byte) e lo zip `_skin`, invariato. Cache `temp/levels/magliaso_pura` svuotata.
- **Nella nightly:** ai_graph scrive `"overObjects": true` sulle 61 AI road che hanno un nodo più di 1 m sopra il terreno, tra cui `tlm_39`, `tlm_238`, `tlm_133` e `strada_cantonale_i1_0_2`. Le 3.462 AI road hanno tutte `useSubdivisions` false.
- **Metodo:** lo stesso del giro 2 (`../test_gioco_v2/report_v2.md`), estensione `strumenti/trafficotest3.lua`. Solo i punti A (rotonda di Magliaso) e B (cantonale/vicolo, 684,-1021), con 12 auto per 4 minuti ciascuno. Le auto vengono riparate e ridistribuite su tutti i link entro 15-180 m (12/12 in tutti e due i punti) e la registrazione parte 4 s dopo.

## 1. Controllo del grafo in gioco (`check_grafo.json`)

Per ogni road ho letto la quota dei nodi con `getNodePosition` e l'ho confrontata con il terreno nello stesso punto:

| road | overObjects | z nodi in gioco | terreno sotto | esito |
|---|---|---|---|---|
| `tlm_39` (ponte a nord della rotonda) | 1 | 300,5-300,6 | 293,6-300,3 | **sull'impalcato** (nel giro 2: 293,6-296,6) |
| `tlm_238` (ponte, altra metà) | 1 | 300,6 | 293,6-300,4 | **sull'impalcato** |
| `tlm_133` (viadotto, 4270,5790) | 1 | 324,4-325,2 | 312,1-316,7 | sul viadotto |
| `strada_cantonale_i1_0_2` (cantonale accanto al vicolo) | 1 | 303,5-307,6 | 303,1-307,4 | sul muro di sostegno |
| `tlm_410` (passa SOTTO `tlm_133`) | 0 | 313,7-314,3 | = terreno | resta a terra |
| `tlm_2713` (passa SOTTO `tlm_133`) | 0 | 315,7-316,0 | = terreno | resta a terra |
| `tlm_1052` (vicolo sotto la cantonale) | 0 | 302,9-303,3 | = terreno | resta a terra |
| `tlm_42`, `tlm_1093` | 0 | = terreno | | invariate |

- **Navgraph:** `tlm_2382` a **300,6** (giro 2: 296,6). Gli altri nodi nella zona del ponte (`nav_ponte.json`) sono `tlm_1096` a 300,5, `tlm_421_1` a 300,4 e `tlm_422_1` a 300,4.
- I nodi intermedi `tlm_391…394` non ci sono più: con i soli punti di controllo, `tlm_39` ha un nodo all'inizio e uno alla fine, e il grafo li unisce.
- Con il mio metodo (campionamento ogni 2 m, scarto in pianta < 2,5 m, dislivello > 3,5 m) trovo **solo 2 AI road che passano sotto una road con overObjects**, `tlm_410` e `tlm_2713`, ed entrambe restano a terra. Sotto il ponte di Magliaso non passa nessuna AI road.
- **`dz_grafo.json`: nessun link con scarto auto-grafo oltre 2 m.** Nel giro 2 erano +6,0/+6,3 m su `tlm_391→393→394`.

## 2. Confronto giro 2 → giro 3

| | A rotonda, giro 2 | A rotonda, giro 3 | B cantonale/vicolo, giro 2 | B cantonale/vicolo, giro 3 |
|---|---|---|---|---|
| auto in moto ogni 30 s (CSV) | 11 11 10 11 4 3 1 0 | 4 ¹ 12 10 11 5 3 1 1 | 12 8 4 4 3 1 1 2 | 12 8 8 7 6 6 6 6 |
| campioni in moto (>1 m/s) | 44 % | 39 % | 27 % | **54 %** |
| urti | 8 (7 sul ponte) | **4 (0 sul ponte)** | 8 (2 sul ponte) | 11 (0 sul ponte) |
| "gira su se stessa" | 4 | **0** | 16 | **4** |
| retromarce | 21 | **7** | 34 | **5** |
| fuori strada (>10 m dal grafo) | 0 | 0 | 9 | **0** |
| auto ferme >20 s (episodi) | 16 | 15 | 11 | 11 |

¹ A t=0 le auto erano appena posate e ancora ferme. A t=10 s ne andavano 11 su 12.

**Il ponte non è più un problema:** zero urti e zero giri su se stessi. Restano 3 auto ferme in coda alla fine sud del ponte (777-783, -1094…-1098, `tlm_2382→421_1→423_1`), ma ferme dietro la coda per entrare nella rotonda, senza girare in tondo (§3.3). Nel giro 2 sul ponte c'erano 7 urti in A e 2 in B, più 5 auto bloccate per 75-205 s. In B la quota di auto in moto è raddoppiata e dopo 4 minuti ne girano ancora 5-6 su 12. **In A però il traffico si ferma ancora entro 3 minuti**, per motivi diversi dal ponte (§3).

## 3. Cosa ferma ancora il traffico

1. **Lampioni sulla cantonale (`strada_cantonale_i1_0_42→43`, 459,-961).** 4 urti contro lo stesso lampione (`italy_light_single` a (459.1,-963.7), 2,3 m dall'urto), a **7,6-11,5 m/s**. Le auto arrivano a 1,5 m dall'asse e scartano verso l'esterno (fino a 2,1 m) per la curva. Nel giro 2 qui c'erano già 2 urti. Un altro lampione è stato colpito a (288.0,-893.3) (`i1_0_441→442`, 8,1 m/s, lampione a 1,2 m). Questi lampioni andrebbero allontanati dalla carreggiata, oppure ai_graph.lane_clear dovrebbe vederli come ostacolo, come già fa con il lampione di Pura.
2. **Bivio vicolo/cantonale (682.6…684.4, -1013).** **In tutti e tre i giri** le auto si fermano qui dopo un urto a 1,5-7 m/s, e adesso anche le auto che arrivano dalla rotonda (35154 e 34592 in A). Le auto sono sul link `tlm_105211→105214` del vicolo. In forest/items trovo solo vegetazione di bordo a 1,7-2 m; probabilmente c'è il muro della cantonale o la scarpata. In B anche 34871 e 35250 restano qui ferme per tutto il test.
3. **Lato sud della rotonda (752-778, -1093…-1136).** 7 auto restano ferme 95-161 s su `tlm_2843/2845`, `tlm_491`, `tlm_2835-10722` e `tlm_421…428_1`, senza urti (3 di queste alla fine sud del ponte). Ci sono anche 6 retromarce brevi a (771.8,-1108) su `tlm_428_1→429_1`. Le auto si bloccano tra loro nell'immissione nella rotonda: lì il limite del giro 1 è ancora presente, ma non c'entra il ponte.
4. Urti isolati: (634,-933) su `i1_0_230…233`, 2 auto a 4,6-5,1 m/s senza oggetti entro 6 m; (795.5,-1012.3) a 8,1 m/s, vegetazione di bordo a 2,5 m; (1092.6,-972.1).

Contromano: 13 casi in A e 43 in B, tutti di 1-6 s sui rami della rotonda (`tlm_491`, `tlm_2835-10722`, `tlm_1061_j1x`). Come nei giri 1 e 2 sono il ramo d'uscita restituito da `findClosestRoad`, non auto contromano. Log del gioco: solo l'errore normale `OnlineServiceProvider: Steam`.

## File
- `traffic_A_rotonda_magliaso.csv`, `traffic_B_cantonale_vicolo.csv`.
- `eventi.csv`, `eventi_summary.json`, `teleports.json`.
- `check_grafo.json` (nodi delle road + terreno), `nav_*.json` (compreso `nav_ponte.json`), `dz_grafo.json`, `points.json`, `beamng_estratto.log`.
- `screenshot/` A_040, A_160, B_040, B_220.
- `strumenti/trafficotest3.lua`.
