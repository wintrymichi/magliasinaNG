# Prova in gioco verge_grass v2 (magliaso_verge_test2.zip), 2026-12-13

PC DESKTOP-OUPOLOA, BeamNG 0.40.6.0.312033 (G:\SteamLibrary, D3D12, RTX 4070 12 GB, 31 GB RAM), 2560x1369 in finestra.
Mod: v32_test attivo + override estratto in mods\unpacked\zz_magliaso_verge_test2 (v311 disattivato, vecchio zz_magliaso_verge_test tolto).
Avvio automatico: `Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngverge2`
(script mngverge2.lua in questa cartella). Interfaccia nascosta, audio 0, limite FPS in background tolto durante la misura,
giro degli spot due volte (il primo solo per caricare le texture), foto al secondo giro con il limite a 30 fps.

## Caricamento (cache temp\levels vuota = a freddo)

| | verge 2 | prova D (verge 1, cache calda) | v3.1.2 nightly patchata (freddo) |
|---|---|---|---|
| totale | **593 s** | 123 s | 581 s |
| oggetti | 515 s | 45 s | 504 s |
| fisica | 49 s | 50 s | - |

Forest: 2 193 867 elementi (di cui 1 363 002 ciuffi edge_tuft_a/b/c), letti in 8.7 s.
Il tempo a freddo è in linea con la nightly (+12 s): i ciuffi pesano poco sul caricamento.

## RAM / VRAM (processo del gioco, campioni ogni 5 s)

- RAM privata: picco **28.9 GB** (in gioco 24-28 GB), working set 10-15 GB (picco 18 GB durante il caricamento).
- VRAM dedicata del gioco: picco **7.8 GB** (GPU totale 9.0 GB su 12).
- Non ho la misura della prova D per un confronto diretto. 28.9 GB di memoria privata su 31 GB fisici sono vicini al limite:
  1.36 milioni di ciuffi sono tanti oggetti.

## FPS (secondo giro, senza limite)

| spot | D (verge 1) | verge 2 |
|---|---|---|
| 1_prato_ovest | 64.1 | 64.6 |
| 8_bordo_prato_ovest | 63.3 | 61.2 |
| 3_prato_sudovest | 65.1 | 63.7 |
| 4_magliaso | 63.6 | 65.1 |
| 6_piana_tresa | 78.6 | 80.2 |
| 7_bordo_magliaso | 66.5 | 67.5 |
| 5_prato_alto | 76.4 | 78.6 |

Differenze di ±2 fps = rumore di misura: i ciuffi non costano FPS visibili.

## Ciuffi al bordo (misura nel gioco + foto)

Controllo con raycast sulla collisione statica, entro 40 m dagli spot 8 e Magliaso (4/7):

| | spot 8 | Magliaso |
|---|---|---|
| ciuffi | 618 | 1165 |
| asfalto entro 0.25 m | 54 | 99 |
| entro 0.5 m | 276 | 542 |
| entro 1 m | 109 | 213 |
| entro 2 m | 179 | 311 |
| oltre 2 m | 0 | 0 |
| sospesi > 8 cm | 0 | 0 |
| affondati > 8 cm | 31 | 17 |
| su una mesh (asfalto/marciapiede) | 34 | 36 |

- **Arrivano fino al bordo**: la metà dei ciuffi è entro 0.5 m dall'asfalto, il 9 % entro 25 cm.
  Nelle foto l'erba tocca il ciglio quasi ovunque.
- **Sull'asfalto**: nelle foto nessuno. I 34/36 ciuffi "su una mesh" e quelli "affondati" (fino a -2.6/-3 m sotto la mesh)
  hanno sopra un oggetto statico (ponte, muro, tetto o bordo di un marciapiede), non stanno sulla carreggiata.
  Mediana dell'altezza rispetto al terreno 0.00-0.01 m, massimo +0.04 m: nessun ciuffo sospeso.
- **Lame**: dritte, base scura in basso e punte in alto. Non vedo texture capovolte né lame che si vedono di taglio.
- **Cosa resta**: sotto i ciuffi si vede ancora la striscia chiara di ghiaia della texture del terreno (largh. 0.3-1 m)
  in alcuni tratti (spot 8 a sinistra, Magliaso a destra): l'erba "spunta" dalla ghiaia invece di coprirla.
  Tra un ciuffo e l'altro resta il prato dipinto del terreno; i ciuffi sono a gruppi, non un tappeto continuo.

## Foto

- v2_<spot>.jpg: i 7 spot (stesse posizioni di mngverge / prova D)
- confronto_zoom_8_D_vs_v2.jpg, confronto_zoom_magliaso_D_vs_v2.jpg: stesso ritaglio, prova D a sinistra, verge 2 a destra
- vicino_<spot>.jpg: telecamera a 2 m da un ciuffo al bordo, 0.9 m di altezza
- zoom_<spot>.jpg: stessa posizione con FOV 25 (centrato sulla strada, poco utile per il bordo)
- report.txt: uscita grezza dello script; mem.csv: RAM/VRAM ogni 5 s dalla fine del caricamento (mem_caricamento.csv durante il caricamento, vedi nota)

Nota: il primo campionatore di memoria leggeva il processo sbagliato (il gioco apre più processi BeamNG.drive.x64, CEF),
le colonne RAM di mem_caricamento.csv valgono solo dalla seconda metà; la VRAM totale (nvidia-smi) è giusta.

Dopo la prova ho ripristinato tutto: settings.json, db.json (v311 attivo, test disattivati), il vecchio zz_magliaso_verge_test.zip al suo posto,
la cache temp\levels\magliaso_pura di prima. Ho tolto la cartella unpacked e lo script.
