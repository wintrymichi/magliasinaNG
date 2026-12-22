# Prova in gioco verge_grass v3 (magliaso_verge_test3.zip), 2026-12-13

PC DESKTOP-OUPOLOA, BeamNG 0.40.6.0.312033 (G:\SteamLibrary, RTX 4070 12 GB, 31 GB RAM), 2560x1369 in finestra.
Mod: v32_test attivo + override estratto in mods\unpacked\zz_magliaso_verge_test3 (v311 e il vecchio zz_magliaso_verge_test disattivati;
nel log montati solo questi due). Avvio: `Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json -onLevelLoad_ext mngverge3`
(mngverge3.lua in questa cartella = mngverge2.lua con il filtro sui nuovi tipi edge_tuft/edge_tall/edge_lawn e un conteggio per tipo).
Cache temp\levels\magliaso_pura messa da parte prima (= a freddo), UI nascosta, audio 0, FPS senza limite, foto a 30 fps,
giro degli spot due volte (tengo il secondo). Stessa procedura e stesse posizioni della prova verge2.

## Caricamento (a freddo)

| | verge 2 | verge 3 |
|---|---|---|
| totale | 593 s | **596 s** |
| oggetti | 515 s | 519 s |
| fisica | 49 s | 48 s |

Forest: 2 738 539 elementi (verge 2: 2 193 867), di cui 1 907 674 ciuffi di bordo (verge 2: 1 363 002):
edge_lawn_a/b 456k+455k, edge_tall_a/b/c 150k ciascuno, edge_tuft_a/b/c 217k/197k/132k.

## RAM / VRAM (processo BeamNG.drive.x64 con il working set più grande, campioni ogni ~6 s, mem.csv)

| | verge 2 | verge 3 |
|---|---|---|
| working set in gioco | 10.0-15.2 GB | **12.7-18.3 GB** |
| working set picco (caricamento) | ~18 GB | 18.7 GB |
| private bytes picco | 28.9 GB | 28.8 GB |
| private bytes in gioco | 24.3-28.9 GB | 24.2-28.8 GB |
| VRAM del processo, picco | 7.8 GB | 7.7 GB |
| GPU totale (nvidia-smi), picco | 9.0 GB | 9.1 GB |

Alla fine del giro (stesso punto): verge 2 WS 11.8 / private 24.8 GB, verge 3 WS 13.2 / private 24.8 GB.
I private bytes non cambiano; il working set (RAM fisica davvero usata) sale di circa 1.5-3 GB con +545 000 ciuffi.

## FPS (secondo giro, senza limite)

| spot | verge 2 | verge 3 |
|---|---|---|
| 1_prato_ovest | 64.6 | **3.7 (blocco, vedi sotto)** |
| 8_bordo_prato_ovest | 61.2 | 59.5 |
| 3_prato_sudovest | 63.7 | 62.3 |
| 4_magliaso | 65.1 | 63.2 |
| 6_piana_tresa | 80.2 | 76.9 |
| 7_bordo_magliaso | 67.5 | 65.6 |
| 5_prato_alto | 78.6 | 74.7 |

Esclusa la 1: da -1.4 a -3.9 fps (-2..-5 %).
Spot 1: il primo spot del secondo giro è stato misurato durante un blocco (3.7 fps) e nella foto v3_1_prato_ovest.jpg
il prato lontano (GroundCover) non c'è ancora: si vedono solo i ciuffi di bordo sul terreno dipinto. Un minuto dopo,
dalla stessa posizione (spot 8), il prato è completo. Da ripetere se serve il numero; la foto 1 non vale come confronto.

## Ciuffi al bordo (raycast sulla collisione statica, entro 40 m dagli spot 8 e Magliaso)

| | spot 8 | Magliaso |
|---|---|---|
| ciuffi | 870 | 1593 |
| asfalto entro 0.25 m | 127 | 184 |
| entro 0.5 m | 297 | 593 |
| entro 1 m | 140 | 272 |
| entro 2 m | 305 | 544 |
| entro 4 m / oltre | 1 / 0 | 0 / 0 |
| sospesi > 8 cm | 0 | 0 |
| affondati > 8 cm | 49 | 37 |
| su una mesh (asfalto/marciapiede) | 75 | 74 |

Erba alta (edge_tall) entro 0.25 m dall'asfalto: 82 (spot 8) e 107 (Magliaso); ciuffi corti: 44 e 77.
Mediana dell'altezza sul terreno 0.00-0.01 m, massimo +0.04 m. I ciuffi "su una mesh" / "affondati" sono, come in verge 2,
sotto un oggetto statico (ponte, muro, marciapiede): nelle foto nessuno sulla carreggiata.

## Cosa si vede (foto)

- **Striscia chiara di ghiaia: sparita.** Allo spot 8 e a Magliaso il terreno sotto l'erba è verde fino al ciglio dell'asfalto
  (confronto_zoom_8_v2_vs_v3.jpg, confronto_zoom_magliaso_v2_vs_v3.jpg).
- **Erba fino al bordo:** i ciuffi toccano il ciglio ovunque nelle foto 8, 7 e vicino_*.
- **Sulla carreggiata:** nessun ciuffo e nessuna lama sull'asfalto nelle foto, anche dove l'erba alta sta a meno di 25 cm
  (le lame alte restano dritte, non si piegano oltre il ciglio).
- **Fiori ed erba alta:** dritti, fiore in alto e stelo in basso, non capovolti né tagliati (vicino_8, vicino_7: margherite,
  fiori viola e gialli, spighe dell'erba alta).
- **Continuità del prato:** molto meglio di verge 2 (stesso verde, niente ghiaia), ma non ancora un unico manto: nei primi
  1.5-2 m dal bordo l'erba è a ciuffi radi con il terreno dipinto tra un ciuffo e l'altro, mentre più in là il prato
  (GroundCover) è un tappeto fitto e più alto, giallo-verde. Si nota soprattutto allo spot 8 a sinistra (v3_8) e in vicino_8:
  la fascia lungo la strada è più bassa e più rada del prato dietro. A Magliaso (pendio con prato più basso) la differenza è minore.

## File

- v3_<spot>.jpg: i 7 spot; zoom_<spot>.jpg (FOV 25); vicino_<spot>.jpg (2 m da un ciuffo al bordo, 0.9 m di altezza)
- confronto_zoom_8_v2_vs_v3.jpg, confronto_zoom_magliaso_v2_vs_v3.jpg: stessi ritagli 1100x700 dei confronti di verge 2
  (da v2/v3_8 a x=250 y=350, da v2/v3_7 a x=1400 y=550), verge 2 a sinistra, verge 3 a destra
- report.txt: uscita dello script; mem.csv: memoria dall'avvio alla fine (caricamento compreso)

Dopo la prova ho ripristinato tutto: settings (invariato tranne gameplay_stat, rimesso com'era), db.json (v311 attivo, test disattivati),
la cache temp\levels\magliaso_pura di prima; tolti mods\unpacked\zz_magliaso_verge_test3 e lo script.
