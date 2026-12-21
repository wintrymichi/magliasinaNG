# Perché le gomme si bucano su MagliasinaNG

Analisi in sola lettura del repo (main a `4bbc6a3` e branch v3 `claude/project-thread-z0snz2`), 16.10.2026. Nessun file modificato, nessun test in gioco.

## Come si buca una gomma in BeamNG (conoscenza generale, non verificata qui)

In BeamNG la gomma è fatta di nodi e travi con una camera a pressione. Si sgonfia quando un colpo concentra tanta forza su pochi nodi e le travi della gomma cedono, come quando si prende un marciapiede di spigolo. Una superficie liscia distribuisce il carico e non buca; uno spigolo vivo a 90°, anche di pochi centimetri, preso a 50-60 km/h, sì. Nelle mappe vanilla le strade sono DecalRoad sul terreno o MeshRoad con i fianchi raccordati, quindi spigoli così non ce ne sono quasi.

## Cause probabili, dalla più importante

### 1. Ogni bordo di strada è uno spigolo verticale con collisione (verificato nel codice)

- Tutte le superfici asfaltate sono mesh statiche con collisione sulla mesh visibile: `beamng/pipeline/bng.py:121` (`collisionType = "Visible Mesh Final"`), usata per le strade in `beamng/pipeline/build_level.py:357`.
- Ogni poligono asfaltato ha sotto il contorno una "gonna" verticale di 50 cm (`beamng/pipeline/road_mesh.py:16`, `SKIRT = 0.5`; costruita in `skirt_bands`, `road_mesh.py:286`). Il bordo della strada è quindi un angolo retto vivo.
- Il terreno sotto e accanto viene scavato 10 cm sotto la strada (`build_level.py:308`).
- La v2.8 ha rialzato il terreno accanto ai bordi (`beamng/pipeline/network_mesh.py:1225`, `paved_edges_step`), ma la superficie resta 4-5 cm sopra il terreno (`network_mesh.py:716-717`) e i bordi non vengono abbassati (`network_mesh.py:1121`, `PAVED_EDGE_DROP = 0.0`).
- Dati del progetto (`beamng/verifica/v2.8/paved_edges/README.md`): fuori dalle zone escluse il bordo sta ancora in mediana 7 cm sopra il terreno, l'8,3 % oltre 15 cm, il 3,1 % oltre 30 cm.
- **Nelle zone escluse (entro 2 m da guard rail, recinzioni, muri, case, ferrovia, parapetti dei ponti: `network_mesh.py:1122`) il gradino è rimasto quello della v2.7: 530 km di bordi su 973.** Lì non è stato misurato; in v2.7 gli altri bordi stavano in mediana 21 cm sopra il terreno, uno su quattro oltre 30 cm, ed è probabile (dedotto) che questi siano simili.

Dedotto: basta che una ruota esca di poco dall'asfalto (in curva, tagliando, nei villaggi stretti) e poi rientri, e la gomma sbatte di spigolo contro un gradino di 5-30 cm. In vanilla lo stesso errore non costa niente.

### 2. Gradini dentro la carreggiata (verificato nei dati di prova)

- La prova di guida virtuale del progetto (`beamng/pipeline/drive_test.py`, risultati in `beamng/verifica/drive_test.json`, generato con la v2.4) conta gradini (STEP, più di 5 cm entro 10 cm) dentro la corsia: 59 sulle strade principali in 10 punti, 576 sulle secondarie in 145 punti (68 oltre 10 cm, 30 oltre 20 cm), e 46 "buchi" (ruota senza superficie sotto) in 6 punti.
- Botte forti (HARD) in v2.8: 12.150 sulle principali (155 punti) e 142.383 sulle secondarie (`beamng/verifica/v2.8/build/README.md:15`). Non sono forature, ma dicono quanto è irregolare la superficie.
- Da dove vengono (dedotto dal codice): due superfici vicine restano separate da un gradino se differiscono di più di 30 cm (`beamng/pipeline/surface_fit.py:42`, `network_mesh.py:58`); ogni poligono prende l'altezza della propria superficie anche dove tocca un'altra (`surface_fit.py:26-28`); le giunzioni tra i blocchi di 128 m vengono saldate solo dove i vertici coincidono (`build_level.py:377`); e la strada cantonale (corridoio di 40 m, `beamng/pipeline/roadheight.py:28`) è costruita con un metodo diverso dal resto della rete (`build_level.py:311`), quindi le strade laterali che ci entrano possono non combaciare.
- Questo combacia con quanto visto in v2.8: l'AI si fermava sui gradini a Mugena, Vezio, Miglieglia e Pura.

Gradini più alti sulle strade principali (coordinate del livello, x/y):

| Strada | Gradino | x, y |
|---|---|---|
| Via Vedeggio | 25 cm | 4182, 4980 |
| Via Violino | 21 cm | 4196, 4975 |
| Via Cantonale | 21 cm | -2686, -598 |
| Via Cantonale | 19 cm | -2690, -601 |
| Via Cantonale | 19 cm | 783, -1102 |
| Via Cantonale | 18 cm | 1111, -967 |

Buchi (ruota senza superficie): Via Mondonico (2205, 2038), Via Giuseppe Soldati (1272, -414), Via Grumo (3937, 5281), Castelrotto nucleo (-2400, 38), Via Roncaccio (-5372, 109).

### 3. Altre fonti minori (dedotte, da verificare in gioco)

- Passaggi a livello: le rotaie hanno collisione (`beamng/pipeline/railway.py:310`) e sporgono 8 mm sopra l'asfalto (`railway.py:55`). Poco, ma con spigoli vivi.
- Rampe e giunti dei ponti: gli impalcati sono mesh a parte (`beamng/pipeline/bridges.py`), possibili gradini all'attacco con la strada.
- Il terreno ha passi di altezza di circa 2,2 cm (`network_mesh.py:716`) su maglia da 1,5 m: dà sobbalzi, difficilmente forature.
- I groundmodel sono quelli standard del gioco (`beamng/pipeline/terrain.py:20-31`: GRASS, DIRT, ASPHALT, GRAVEL, ROCK, MUD): non sono la causa.

## La v3 (branch `claude/project-thread-z0snz2`)

- Non cambia le cause 1 e 2: gonne, scavo e gradini sono gli stessi.
- L'usura stradale nuova (`road_wear.py`) è senza collisione: non c'entra.
- Rischi nuovi: i bancali (20 cm, con collisione) e gli altri oggetti di `street_life.py` sui piazzali e cortili, dove si guida; e lo smussamento delle curve (`smooth_geom.py`) lascia 2.270 m² di fessure tra poligoni (`beamng/verifica/preview/smooth_stats.json`), quasi tutte nel bosco ma almeno una accanto a una strada. Una fessura tra due mesh stradali sarebbe un buco con bordi vivi.

## Cosa resta da verificare

Nessuna di queste cause è stata provata in gioco. Il test che lo confermerebbe: guidare con una macchina vanilla sopra i gradini della tabella e lungo un bordo vicino a un guard rail, uscendo e rientrando con due ruote, e vedere se la gomma si sgonfia.
