# Prompt: porting del Malcantone (MagliasinaNG v3.2) su Unreal Engine 5

> Da incollare in una nuova sessione di Claude Code collegata al repo `wintrymichi/magliasinaNG`.
> Scritto il 18.12.2026. Versioni, nomi dei plugin e CVar vanno ricontrollati nella documentazione Epic
> della versione installata: cambiano da una versione all'altra.

---

## Obiettivo

Porta la mappa del Malcantone di MagliasinaNG v3.2 (oggi un livello di BeamNG.drive) in un **gioco di guida
standalone su Unreal Engine 5** (ultima 5.x stabile, oggi la 5.8), con:

1. la stessa geografia e la stessa geometria: terreno, strade, muri, ponti, edifici, boschi, lago, ferrovia FLP;
2. fisica delle auto con strumenti **ufficiali e gratuiti di Epic** (Chaos Vehicles);
3. **ray tracing** attivabile e regolabile da un menu Impostazioni, insieme alla grafica e ai **comandi
   rimappabili** (tastiera, gamepad, volante).

Rispondi a michi in italiano. Contenuti del repo (codice, README, commit) in inglese.

## Contesto da leggere prima di scrivere codice

- `CLAUDE.md` del repo (errori già fatti: leggilo tutto, vale anche qui; ogni errore nuovo va aggiunto lì).
- `beamng/pipeline/config.py`: sistema di coordinate. Il livello è in metri, origine = un punto LV95
  (EPSG:2056) con fattore di scala `K`; terreno `TER_SIZE` 8192 x 8192 vertici a `TER_SQUARE` 1.5 m
  (≈ 12.3 x 12.3 km), angolo sud-ovest in `(TER_X0, TER_Y0)`.
- `beamng/pipeline/build_level.py` e `package.py`: cosa produce la pipeline e dove (terreno `.ter`,
  shape `.dae`, `items.level.json`, materiali, foreste, AI roads `DecalRoad`, luci, siti).
- L'ultima release v3.2 (due zip: `magliaso_pura_v3.2.zip` + `_skin.zip`), scaricabile via REST API
  (`gh release download` non funziona nel cloud, vedi CLAUDE.md).

## Regola sulle licenze (bloccante)

- **Nulla di BeamNG può finire nel progetto UE**: texture e modelli di Italy/East Coast (guard rail,
  lampioni, alberi, groundcover, materiali `italy_*`, `m_concrete_old`…) sono proprietà di BeamNG GmbH.
  Elenca tutti i materiali/shape che puntano a file del gioco (`dati/game_paths_*.json`, `italy_mats.py`,
  `copy_materials.py`) e sostituiscili con:
  - asset **gratuiti su Fab** con licenza valida per Unreal (Quixel Megascans gratuiti per UE, contenuti
    Epic come City Sample, Substrate Automotive Materials); controlla la licenza di ogni pack e tienine
    l'elenco in `ue/CREDITS.md`;
  - texture prodotte dalla pipeline stessa (muri in gneiss, usura asfalto, scarpate, segnaletica):
    quelle sono del progetto e si possono riusare.
- Dati swisstopo (OGD, attribuzione "© swisstopo"), OSM (ODbL), Mapillary (CC BY-SA): attribuzioni nei
  crediti. Il progetto resta CC BY-NC 4.0; i pack Fab non si ridistribuiscono come sorgente, solo nel gioco
  compilato.

## Architettura

Non convertire lo zip di BeamNG a mano: scrivi un **esportatore** che legge l'output della pipeline e
produce file che Unreal importa da sé, più un plugin/script Python di editor che li piazza.

- `beamng/ue_export/` (Python, nel repo esistente): esporta terreno, mesh, istanze, strade IA, luci.
- Progetto Unreal: **chiedi a michi prima di crearlo** se in una cartella `ue/` di questo repo (con Git LFS)
  o in un repo nuovo (consigliato: il progetto UE pesa decine di GB). Nel frattempo lavora sull'esportatore.
- Import automatico con **Python di editor di Unreal** (`unreal` module, Interchange, `EditorActorSubsystem`),
  lanciabile da riga di comando (`UnrealEditor-Cmd ... -run=pythonscript`), così il livello si rigenera
  a ogni nuova versione della mappa.

### Coordinate

BeamNG: metri, Z in alto, destrorso. Unreal: centimetri, Z in alto, sinistrorso.
`UE = (x * 100, -y * 100, z * 100)` e inverti l'ordine dei vertici dei triangoli (o lascia che lo faccia
l'importatore glTF, che converte già da destrorso: **verifica con un cubo di test asimmetrico** prima di
esportare tutto). Attiva **Large World Coordinates** (default in UE5) e **World Partition**.

### 1. Terreno

- Leggi l'altezza dal `.ter` (uint16 dall'offset 5, Z0/MAXH dal json del terreno; vedi CLAUDE.md).
- Landscape di Unreal: usa una delle **dimensioni consigliate** dalla tabella Epic (es. 8129 x 8129) e
  ricampiona; scala XY 150 cm, scala Z da (MAXH / 512 * 100). Esporta PNG 16 bit o RAW, a tile per
  World Partition se l'import unico è troppo pesante.
- Layer: una weightmap per ogni layer di terreno della pipeline (prato, bosco, roccia, Bank, verge twins…)
  in un Landscape Material con Runtime Virtual Texture; erba e sottobosco con Landscape Grass Type o PCG.
- Alternativa da valutare (UE 5.8, Experimental): **Mesh Terrain** per le sporgenze. Solo come prova.
- La "skin" delle scarpate (`terrain_skin`, ~20 M triangoli) diventa mesh Nanite per tile.

### 2. Mesh (strade, muri, ponti, edifici, case fatte a mano, ferrovia)

- Converti ogni `.dae` in **glTF 2.0 (.glb)** con trimesh o Blender headless, conservando vertex color e
  UV; un file per tile/chunk come nella pipeline.
- Import con Interchange, **Nanite attivo** su tutto ciò che è statico e opaco (edifici, muri, roccia,
  strade). Collisione: per le strade usa la mesh stessa (complex as simple), come in BeamNG; per gli
  edifici box semplici.
- Materiali: un Master Material per famiglia (asfalto, pavé, intonaco, tetti, muri, roccia) con istanze;
  vertex color come in BeamNG (tinta = colore / media della texture). Substrate se la versione lo ha
  attivo di default.
- Overlay (segnaletica, usura, chiazze): decal mesh con Deferred Decal o materiali "mesh decal" con
  offset di profondità; niente z-fighting (in BeamNG serviva `translucentZWrite`, qui verifica a mano).
- Physical Material per superficie (asfalto, ghiaia, sterrato, erba, pavé, bagnato) → serve alla fisica.

### 3. Vegetazione e oggetti ripetuti

- Gli alberi della pipeline (`forest/*.forest4.json`, posizione/scala/rotazione/specie) diventano
  istanze (Instanced Static Mesh / Foliage, o PCG con i punti esportati).
- Modelli: alberi gratuiti Fab/Megascans (faggio, castagno, abete come nel Malcantone) o il
  **Procedural Vegetation Editor** di UE 5.8 (Experimental) con Nanite foliage.
- Lampioni, guard rail, cartelli, pali, panchine: rimodellare o prendere da Fab gratuito; posizioni dalla
  pipeline. Le luci dei lampioni come Spot Light verso il basso (vedi CLAUDE.md "Night lights") e
  **MegaLights** (Production-Ready in 5.8) per averle tutte con ombre.

### 4. Acqua, cielo, ora del giorno

- Lago di Lugano/Ceresio e Tresa: plugin Water di Epic oppure mesh piana con materiale proprio (decidi
  dopo una prova; il plugin Water è ancora Experimental/Beta).
- Sky Atmosphere + Volumetric Clouds + Directional Light, ciclo giorno/notte.

### 5. Fisica delle auto (ufficiale e gratuita)

- Plugin **Chaos Vehicles** (`ChaosVehiclesPlugin`): `AWheeledVehiclePawn` +
  `UChaosWheeledVehicleMovementComponent` (motore, cambio, differenziale, sospensioni, pneumatici).
  Parti dal **template Vehicle** di Unreal (gratuito, ha una sportiva e un fuoristrada già tarati).
- Valuta **Chaos Modular Vehicles** (`ChaosModularVehicle`) solo se serve un'auto componibile; è più
  giovane, parti dal sistema classico.
- Auto: modelli gratuiti di Epic (template, City Sample su Fab) con licenza per UE. Almeno: un'utilitaria
  e una berlina tipo quelle svizzere, tarate su dati reali (massa, coppia, rapporti).
- Attrito per Physical Material (asfalto bagnato, ghiaia, erba) tramite le tabelle di attrito dei pneumatici.
- Telecamere: abitacolo (posto guida), cofano, inseguimento, libera (Shift+C come nel Ticino).
- Avvisa michi in modo chiaro: Chaos non è soft-body; **danni e deformazioni come in BeamNG non ci
  saranno** (al massimo pannelli che si staccano). È il compromesso principale del porting.
- Traffico IA (fase successiva, facoltativa): strade IA esportate come spline/ZoneGraph, traffico con
  Mass (come City Sample). Sensi unici, rotonde e precedenze da `ai_roads.py`/`signals.json`.

### 6. Menu Impostazioni: ray tracing, grafica, comandi

UI in UMG; impostazioni in una sottoclasse di `UGameUserSettings` salvata su file, applicata all'avvio.

**Requisiti progetto:** DirectX 12, SM6, *Support Hardware Ray Tracing* attivo, Lumen GI e riflessioni,
Virtual Shadow Maps.

**Grafica**
- Preset: Basso / Medio / Alto / Epico / Cinematico (Scalability) + "Personalizzato".
- **Ray tracing**: Disattivato (Lumen software o GI statica) / Lumen Lite (5.8) / Lumen hardware RT /
  Lumen hardware RT alta qualità (riflessioni RT incluse traslucidi, `HitLighting` se l'hardware regge).
  Controlli separati: riflessioni RT on/off e qualità, ombre (Virtual Shadow Maps vs ombre RT),
  MegaLights on/off. Usa le CVar documentate per la versione installata (`r.Lumen.HardwareRayTracing`,
  `r.Lumen.Reflections.HardwareRayTracing`, ecc.: **verificale** nella "Lumen Performance Guide" e
  "Ray Tracing Performance Guide" di Epic). Alcuni interruttori generali (es. `r.RayTracing`) richiedono
  il riavvio: mostra "richiede riavvio" invece di applicarli a caldo.
  Se la GPU non supporta RT (`GRHISupportsRayTracing`), opzione grigia con spiegazione.
- Upscaling: TSR (Epic), più DLSS / FSR / XeSS tramite i plugin gratuiti ufficiali di NVIDIA/AMD/Intel
  (attenzione alle loro licenze di distribuzione); percentuale di risoluzione, frame generation se c'è.
- Risoluzione, finestra/schermo intero, VSync, limite FPS (30/60/120/illimitato), FOV, motion blur,
  distanza vegetazione, qualità ombre/texture/effetti.
- Contatore FPS e VRAM attivabile (serve per i test).

**Comandi**
- **Enhanced Input** con *Player Mappable Keys* e `UEnhancedInputUserSettings` (rimappatura salvata).
- Profili: tastiera+mouse, gamepad (Xbox/PlayStation), **volante** (verifica come Unreal legge i volanti
  Logitech/Thrustmaster: plugin Raw Input di Epic o SDK del produttore; force feedback solo se gratuito e
  ridistribuibile).
- Per ogni asse: zona morta, sensibilità, linearità, inverti. Vibrazione/force feedback on/off.
- Azioni: sterzo, gas, freno, freno a mano, marcia su/giù, cambio auto/manuale, telecamera, guarda
  indietro, reset auto, fari, clacson, pausa, mappa.
- Pulsante "Ripristina predefiniti", rilevamento conflitti fra tasti.

## Fasi (ogni fase si chiude con screenshot/render mostrati a michi)

1. **Prova di fattibilità** (1 km² intorno al ponte di Magliaso): terreno + strade + edifici + un'auto
   del template che guida. Confronta con uno screenshot di BeamNG dalla stessa posa.
2. Esportatore completo + World Partition su tutta la mappa; misura tempo di import, dimensione, FPS.
3. Sostituzione di tutti gli asset BeamNG (lista licenze in `ue/CREDITS.md`).
4. Fisica: tarare le auto, Physical Materials, telecamere.
5. Menu Impostazioni (ray tracing + grafica + comandi) e salvataggio.
6. Pacchetto Windows (Shipping), test sul PC di michi.
7. (Facoltativa) traffico IA.

## Regole di lavoro

- Nel cloud non c'è GPU né Unreal: l'esportatore si scrive e si testa nel cloud (con file di prova); import,
  build e test girano sul PC di michi (il PC principale, RTX 4070 12 GB) via Remote Control. Chiedi a michi
  prima di installare Unreal (~60-100 GB) e su quale disco.
- Ogni test in gioco: audio a 0, vibrazione spenta, FPS limitati a 30 se non si misurano gli FPS, e
  ripristino alla fine. Aspetta che le texture siano caricate prima degli screenshot.
- Prima di misurare prestazioni: stessa posa, stessa risoluzione, con e senza RT, con e senza MegaLights.
  Riporta FPS, VRAM, RAM, tempo di caricamento.
- Niente pubblicazione (release, sito, social) senza l'ok di michi.
- Branch dedicato (`ue5-port` o quello assegnato), push spesso, PR solo dopo aver chiesto.
- Ogni errore o tentativo fallito va in `CLAUDE.md` sotto una sezione nuova "Unreal port".

## Fonti ufficiali da consultare

- Chaos Vehicles: https://dev.epicgames.com/documentation/en-us/unreal-engine/how-to-set-up-vehicles-in-unreal-engine
- Chaos Modular Vehicles: https://dev.epicgames.com/documentation/unreal-engine/chaos-modular-vehicles
- Lumen Performance Guide: https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine
- Ray Tracing Performance Guide: https://dev.epicgames.com/documentation/unreal-engine/ray-tracing-performance-guide-in-unreal-engine
- MegaLights: https://dev.epicgames.com/documentation/en-us/unreal-engine/megalights-in-unreal-engine
- Enhanced Input: https://dev.epicgames.com/documentation/unreal-engine/enhanced-input-in-unreal-engine
- Enhanced Input User Settings: https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UEnhancedInputUserSettings
- Novità UE 5.8: https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-5-8-release-notes
- Materiali auto Substrate gratuiti (Fab): https://www.unrealengine.com/news/get-over-280-production-ready-automotive-substrate-materials-for-ue-5-7-free-on-fab
